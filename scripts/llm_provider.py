"""
LLM 프로바이더 유틸리티 모듈
- 모든 LLM API 호출이 이 파일을 통해서만 이루어진다
- 프로바이더 교체 시 이 파일만 수정하면 된다
"""

import os
import json
import logging
import time
from pathlib import Path
from typing import Optional

from dotenv import load_dotenv

load_dotenv()

logger = logging.getLogger(__name__)

# 프로젝트 루트 경로
PROJECT_ROOT = Path(__file__).parent.parent

# 기본 설정
DEFAULT_CONFIG = {
    "provider": "gemini",
    "models": {
        "intake": "gemini-2.0-flash",
        "research": "gemini-2.0-flash",
        "copy": "gemini-2.0-flash",
        "design": "gemini-2.0-flash",
        "prompt_gen": "gemini-2.0-flash",
    },
    "image_provider": "gemini",
    "image_model": "gemini-2.0-flash-exp",
}

# 모듈 레벨 설정 캐시
_config: Optional[dict] = None


def load_config(config_path: Optional[str] = None) -> dict:
    """
    설정을 로드한다. 우선순위:
    1. config_path로 지정된 JSON 파일
    2. 프로젝트 루트의 llm_config.json
    3. .env 파일의 환경변수
    4. 기본값 (Gemini)
    """
    global _config

    config = dict(DEFAULT_CONFIG)

    # 1. JSON 설정 파일 로드
    json_path = config_path or str(PROJECT_ROOT / "llm_config.json")
    if os.path.exists(json_path):
        try:
            with open(json_path, "r", encoding="utf-8") as f:
                file_config = json.load(f)
            # 최상위 키 병합
            for key, value in file_config.items():
                if isinstance(value, dict) and isinstance(config.get(key), dict):
                    config[key].update(value)
                else:
                    config[key] = value
            logger.info(f"Config loaded from {json_path}")
        except (json.JSONDecodeError, OSError) as e:
            logger.warning(f"Failed to load config from {json_path}: {e}")

    # 2. 환경변수 오버라이드
    env_provider = os.getenv("LLM_PROVIDER")
    if env_provider:
        config["provider"] = env_provider

    # API 키 설정
    config["api_keys"] = {
        "gemini": os.getenv("GEMINI_API_KEY", ""),
        "openai": os.getenv("OPENAI_API_KEY", ""),
        "anthropic": os.getenv("ANTHROPIC_API_KEY", ""),
    }

    _config = config
    return config


def get_config() -> dict:
    """캐시된 설정을 반환한다. 없으면 로드한다."""
    global _config
    if _config is None:
        return load_config()
    return _config


def get_model_for_step(step_name: str) -> str:
    """파이프라인 단계 이름으로 사용할 모델명을 반환"""
    config = get_config()
    models = config.get("models", {})
    model = models.get(step_name)
    if not model:
        raise ValueError(
            f"No model configured for step '{step_name}'. "
            f"Available steps: {list(models.keys())}"
        )
    return model


def get_api_key(provider: Optional[str] = None) -> str:
    """현재 프로바이더의 API 키를 반환"""
    config = get_config()
    provider = provider or config["provider"]
    api_keys = config.get("api_keys", {})
    key = api_keys.get(provider, "")
    if not key:
        # 환경변수에서 직접 시도
        env_map = {
            "gemini": "GEMINI_API_KEY",
            "openai": "OPENAI_API_KEY",
            "anthropic": "ANTHROPIC_API_KEY",
        }
        env_name = env_map.get(provider, "")
        key = os.getenv(env_name, "")
    return key


def call_llm(
    system_prompt: str,
    user_message: str,
    step_name: str,
    response_format: str = "json",
    temperature: float = 0.7,
    max_retries: int = 2,
) -> str:
    """
    프로바이더에 관계없이 동일한 인터페이스로 LLM을 호출한다.

    - provider가 "openai"면 OpenAI API 호출
    - provider가 "anthropic"면 Anthropic API 호출
    - provider가 "gemini"면 Google Gemini API 호출

    반환: LLM 응답 텍스트 (JSON 문자열 또는 일반 텍스트)
    """
    config = get_config()
    provider = config["provider"]
    model = get_model_for_step(step_name)

    logger.info(f"[{step_name}] Calling {provider}/{model} (format={response_format})")

    dispatch = {
        "openai": _call_openai,
        "anthropic": _call_anthropic,
        "gemini": _call_gemini,
    }

    call_fn = dispatch.get(provider)
    if not call_fn:
        raise ValueError(
            f"Unsupported provider: '{provider}'. "
            f"Supported: {list(dispatch.keys())}"
        )

    last_error = None
    for attempt in range(1, max_retries + 1):
        try:
            response = call_fn(model, system_prompt, user_message, temperature)

            # JSON 응답 형식이면 파싱 검증
            if response_format == "json":
                try:
                    json.loads(response)
                except json.JSONDecodeError:
                    # JSON 블록 추출 시도
                    extracted = _extract_json(response)
                    if extracted:
                        response = extracted
                    elif attempt < max_retries:
                        logger.warning(
                            f"[{step_name}] JSON parse failed (attempt {attempt}/{max_retries}), retrying..."
                        )
                        last_error = f"Invalid JSON response: {response[:200]}"
                        time.sleep(1)
                        continue
                    else:
                        logger.warning(
                            f"[{step_name}] JSON parse failed after {max_retries} attempts, returning raw text"
                        )

            logger.info(f"[{step_name}] Response received ({len(response)} chars)")
            return response

        except Exception as e:
            last_error = str(e)
            logger.error(f"[{step_name}] Error (attempt {attempt}/{max_retries}): {e}")
            if attempt < max_retries:
                time.sleep(2)

    raise RuntimeError(
        f"[{step_name}] LLM call failed after {max_retries} attempts. Last error: {last_error}"
    )


def _extract_json(text: str) -> Optional[str]:
    """텍스트에서 JSON 블록을 추출한다."""
    # ```json ... ``` 패턴
    import re

    match = re.search(r"```(?:json)?\s*\n?(.*?)\n?```", text, re.DOTALL)
    if match:
        candidate = match.group(1).strip()
        try:
            json.loads(candidate)
            return candidate
        except json.JSONDecodeError:
            pass

    # { ... } 패턴 (가장 바깥쪽)
    start = text.find("{")
    end = text.rfind("}")
    if start != -1 and end != -1 and end > start:
        candidate = text[start : end + 1]
        try:
            json.loads(candidate)
            return candidate
        except json.JSONDecodeError:
            pass

    return None


# ─────────────────────────────────────────────
# 프로바이더별 내부 구현
# ─────────────────────────────────────────────


def _call_openai(
    model: str, system_prompt: str, user_message: str, temperature: float
) -> str:
    """OpenAI API 호출 내부 구현"""
    try:
        from openai import OpenAI
    except ImportError:
        raise ImportError(
            "openai 패키지가 필요합니다: pip install openai"
        )

    api_key = get_api_key("openai")
    if not api_key:
        raise ValueError("OPENAI_API_KEY가 설정되지 않았습니다.")

    client = OpenAI(api_key=api_key)

    response = client.chat.completions.create(
        model=model,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_message},
        ],
        temperature=temperature,
    )

    return response.choices[0].message.content


def _call_anthropic(
    model: str, system_prompt: str, user_message: str, temperature: float
) -> str:
    """Anthropic API 호출 내부 구현"""
    try:
        import anthropic
    except ImportError:
        raise ImportError(
            "anthropic 패키지가 필요합니다: pip install anthropic"
        )

    api_key = get_api_key("anthropic")
    if not api_key:
        raise ValueError("ANTHROPIC_API_KEY가 설정되지 않았습니다.")

    client = anthropic.Anthropic(api_key=api_key)

    response = client.messages.create(
        model=model,
        max_tokens=8192,
        system=system_prompt,
        messages=[
            {"role": "user", "content": user_message},
        ],
        temperature=temperature,
    )

    return response.content[0].text


def _call_gemini(
    model: str, system_prompt: str, user_message: str, temperature: float
) -> str:
    """Google Gemini API 호출 내부 구현"""
    try:
        from google import genai
    except ImportError:
        raise ImportError(
            "google-genai 패키지가 필요합니다: pip install google-genai"
        )

    api_key = get_api_key("gemini")
    if not api_key:
        raise ValueError("GEMINI_API_KEY가 설정되지 않았습니다.")

    client = genai.Client(api_key=api_key)

    # system_prompt + user_message를 하나의 contents로 결합
    combined_prompt = f"{system_prompt}\n\n---\n\n{user_message}"

    response = client.models.generate_content(
        model=model,
        contents=combined_prompt,
        config=genai.types.GenerateContentConfig(
            temperature=temperature,
        ),
    )

    return response.text


# ─────────────────────────────────────────────
# 테스트 / CLI
# ─────────────────────────────────────────────

if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)

    config = load_config()
    print("=== LLM Provider Config ===")
    print(f"Provider: {config['provider']}")
    print(f"Models: {json.dumps(config['models'], indent=2)}")
    print(f"Image Provider: {config['image_provider']}")
    print(f"Image Model: {config['image_model']}")

    api_key = get_api_key()
    if api_key:
        print(f"API Key: {api_key[:10]}...")
    else:
        print("API Key: NOT SET")

    print("\n=== Step → Model Mapping ===")
    for step in ["intake", "research", "copy", "design", "prompt_gen"]:
        print(f"  {step}: {get_model_for_step(step)}")
