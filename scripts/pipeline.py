"""
Python 오케스트레이터 - SKILL.md의 역할을 Python으로 대체

5단계 파이프라인을 순차 실행:
  Step 1: intake (정보 수집/구조화)
  Step 2: research (타겟 분석)
  Step 3: copy (섹션별 카피)
  Step 4: design (디자인 방향)
  Step 5: prompt_gen (Gemini 이미지 프롬프트)
  Step 6: 이미지 생성 (gemini_api.py)
  Step 7: 이미지 스티칭 (stitch_images.py)

섹션 수는 scripts/sections_config.py에서 중앙 관리합니다.
"""

import json
import logging
import os
import re
import sys
from pathlib import Path
from typing import Any, Dict, Optional

# 프로젝트 루트 추가
PROJECT_ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from scripts.llm_provider import call_llm, get_config
from scripts.sections_config import get_section_count, get_section_keys

logger = logging.getLogger(__name__)


# ─────────────────────────────────────────────
# 유틸리티 함수
# ─────────────────────────────────────────────


def load_agent_prompt(agent_md_path: str) -> str:
    """
    agents/*.md 파일에서 YAML frontmatter를 제거하고
    본문(시스템 프롬프트)만 추출한다.

    --- ... --- 사이의 YAML 블록을 스킵하고
    나머지 마크다운 텍스트를 반환한다.
    """
    full_path = PROJECT_ROOT / agent_md_path
    with open(full_path, "r", encoding="utf-8") as f:
        content = f.read()

    # YAML frontmatter 제거: --- ... ---
    match = re.match(r"^---\s*\n.*?\n---\s*\n", content, re.DOTALL)
    if match:
        content = content[match.end():]

    return content.strip()


def save_json(output_path: str, data: Any) -> str:
    """JSON 데이터를 파일로 저장한다."""
    full_path = PROJECT_ROOT / output_path if not os.path.isabs(output_path) else output_path
    Path(full_path).parent.mkdir(parents=True, exist_ok=True)

    # data가 문자열이면 JSON으로 파싱 시도
    if isinstance(data, str):
        try:
            data = json.loads(data)
        except json.JSONDecodeError:
            # 파싱 실패 시 텍스트 그대로 저장
            with open(full_path, "w", encoding="utf-8") as f:
                f.write(data)
            logger.info(f"Saved (raw text): {full_path}")
            return str(full_path)

    with open(full_path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    logger.info(f"Saved: {full_path}")
    return str(full_path)


def load_json(file_path: str) -> dict:
    """JSON 파일을 로드한다."""
    full_path = PROJECT_ROOT / file_path if not os.path.isabs(file_path) else file_path
    with open(full_path, "r", encoding="utf-8") as f:
        return json.load(f)


# ─────────────────────────────────────────────
# 파이프라인 단계 정의
# ─────────────────────────────────────────────

PIPELINE_STEPS = [
    {
        "step_name": "intake",
        "agent_file": "agents/01-intake.md",
        "input_files": [],
        "output_file": "output/structured_brief.json",
        "description": "정보 수집 & 구조화",
    },
    {
        "step_name": "research",
        "agent_file": "agents/02-research.md",
        "input_files": ["output/structured_brief.json"],
        "output_file": "output/research_output.json",
        "description": "타겟 분석 & 메시지 프레임",
    },
    {
        "step_name": "copy",
        "agent_file": "agents/03-copy.md",
        "input_files": [
            "output/structured_brief.json",
            "output/research_output.json",
        ],
        "output_file": "output/copy_output.json",
        "description": "섹션별 카피라이팅",
    },
    {
        "step_name": "design",
        "agent_file": "agents/04-design-direction.md",
        "input_files": [
            "output/structured_brief.json",
            "output/research_output.json",
        ],
        "output_file": "output/design_direction.json",
        "description": "디자인 방향 설정",
    },
    {
        "step_name": "prompt_gen",
        "agent_file": "agents/05-prompt-generator.md",
        "input_files": [
            "output/copy_output.json",
            "output/design_direction.json",
        ],
        "output_file": "output/gemini_prompts.json",
        "description": "Gemini 이미지 프롬프트 생성",
    },
]


# ─────────────────────────────────────────────
# 메인 파이프라인
# ─────────────────────────────────────────────


def run_pipeline(
    product_info: dict,
    output_dir: str = "output",
    skip_images: bool = False,
    dry_run: bool = False,
) -> Optional[str]:
    """
    전체 파이프라인 실행

    각 단계에서:
    1. agents/{step}.md 파일을 읽어서 system_prompt로 사용
    2. 이전 단계의 JSON 출력을 user_message로 전달
    3. call_llm()으로 호출 (llm_provider.py 사용)
    4. 결과를 JSON으로 파싱하여 저장

    Args:
        product_info: 제품 정보 딕셔너리
        output_dir: 출력 디렉토리 (프로젝트 루트 기준 상대경로)
        skip_images: True면 이미지 생성 스킵
        dry_run: True면 LLM 호출 없이 프롬프트만 확인

    Returns:
        최종 페이지 경로 또는 None
    """
    abs_output_dir = str(PROJECT_ROOT / output_dir)
    sections_dir = os.path.join(abs_output_dir, "sections")
    Path(sections_dir).mkdir(parents=True, exist_ok=True)

    config = get_config()
    section_count = get_section_count()
    print(f"\n{'='*60}")
    print(f"  상세페이지 생성 파이프라인")
    print(f"  Provider: {config['provider']}")
    print(f"  Sections: {section_count}개")
    print(f"{'='*60}\n")

    # Step 0: 입력 정보 저장
    brief_path = f"{output_dir}/structured_brief.json"
    save_json(brief_path, product_info)
    print(f"[0/5] Brief saved: {brief_path}")

    # Step 1-5: LLM 파이프라인
    for i, step in enumerate(PIPELINE_STEPS, 1):
        step_name = step["step_name"]
        print(f"\n[{i}/5] {step['description']} ({step_name})")
        print(f"       Model: {config['models'].get(step_name, 'N/A')}")

        if dry_run:
            print(f"       [DRY RUN] Skipping LLM call")
            # dry_run 시 빈 출력 파일 생성
            save_json(step["output_file"], {"_dry_run": True, "step": step_name})
            continue

        # 시스템 프롬프트 로드
        system_prompt = load_agent_prompt(step["agent_file"])

        # 입력 데이터 조합
        if step_name == "intake":
            # intake는 원본 product_info를 입력으로 사용
            user_message = json.dumps(product_info, ensure_ascii=False, indent=2)
        else:
            # 이전 단계의 출력을 입력으로 조합
            input_data = {}
            for input_file in step["input_files"]:
                try:
                    data = load_json(input_file)
                    # 파일명에서 키 추출 (e.g., "structured_brief" from "output/structured_brief.json")
                    key = Path(input_file).stem
                    input_data[key] = data
                except (FileNotFoundError, json.JSONDecodeError) as e:
                    logger.warning(f"Failed to load {input_file}: {e}")
            user_message = json.dumps(input_data, ensure_ascii=False, indent=2)

        # 활성 섹션 지시 추가 (copy, prompt_gen 단계)
        active_keys = get_section_keys()
        if step_name in ("copy", "prompt_gen") and len(active_keys) < 13:
            section_instruction = (
                f"\n\n=== 중요: 아래 {len(active_keys)}개 섹션만 생성하세요 ===\n"
                f"생성할 섹션: {', '.join(active_keys)}\n"
                f"위 목록에 없는 섹션은 생성하지 마세요.\n"
            )
            user_message += section_instruction
            print(f"       Active sections: {active_keys}")

        # LLM 호출
        result = call_llm(
            system_prompt=system_prompt,
            user_message=user_message,
            step_name=step_name,
            response_format="json",
        )

        # 결과 저장
        save_json(step["output_file"], result)
        print(f"       Output: {step['output_file']}")

    if dry_run:
        print(f"\n{'='*60}")
        print(f"  [DRY RUN] Pipeline structure verified successfully")
        print(f"{'='*60}")
        return None

    # Step 6: 이미지 생성
    if not skip_images:
        print(f"\n[6/7] 이미지 생성...")
        try:
            from scripts.gemini_api import generate_all_sections

            prompts_path = str(PROJECT_ROOT / output_dir / "gemini_prompts.json")
            if os.path.exists(prompts_path):
                # 활성 섹션만 필터링
                active_keys = set(get_section_keys())
                with open(prompts_path, "r", encoding="utf-8") as f:
                    all_prompts = json.load(f)
                filtered = {k: v for k, v in all_prompts.items()
                            if any(ak in k for ak in active_keys)}
                if filtered:
                    filtered_path = prompts_path.replace(".json", "_filtered.json")
                    with open(filtered_path, "w", encoding="utf-8") as f:
                        json.dump(filtered, f, ensure_ascii=False, indent=2)
                    print(f"       Filtered: {len(filtered)}/{len(all_prompts)} sections")
                    generate_all_sections(filtered_path, sections_dir, delay_between=3.0)
                else:
                    generate_all_sections(prompts_path, sections_dir, delay_between=3.0)
            else:
                print(f"       Warning: {prompts_path} not found, skipping image generation")
        except ImportError as e:
            logger.error(f"Failed to import gemini_api: {e}")
            print(f"       Error: {e}")
    else:
        print(f"\n[6/7] 이미지 생성 스킵")

    # Step 7: 이미지 스티칭
    print(f"\n[7/7] 이미지 스티칭...")
    try:
        from scripts.stitch_images import stitch_from_directory, create_preview

        final_png = os.path.join(abs_output_dir, "final_page.png")
        final_pdf = os.path.join(abs_output_dir, "final_page.pdf")

        result = stitch_from_directory(sections_dir, final_png)
        if result:
            stitch_from_directory(sections_dir, final_pdf)
            preview_path = os.path.join(abs_output_dir, "preview.png")
            create_preview(final_png, preview_path, max_height=2000)

            print(f"\n{'='*60}")
            print(f"  COMPLETE!")
            print(f"  PNG: {final_png}")
            print(f"  PDF: {final_pdf}")
            print(f"  Preview: {preview_path}")
            print(f"{'='*60}")

            return final_png
        else:
            print("       Warning: No section images found for stitching")
    except ImportError as e:
        logger.error(f"Failed to import stitch_images: {e}")
        print(f"       Error: {e}")

    return None


# ─────────────────────────────────────────────
# 샘플 데이터
# ─────────────────────────────────────────────


def create_sample_brief() -> Dict[str, Any]:
    """샘플 제품 정보 Brief"""
    return {
        "product_name": "AI 마케팅 자동화",
        "one_liner": "광고비 50% 절감하는 AI 기반 마케팅 최적화 시스템",
        "target_audience": "월 광고비 100만원 이상 쓰는 스마트스토어 셀러",
        "main_problem": "광고 최적화에 하루 2시간 소비하면서도 ROAS는 제자리",
        "key_benefit": "AI가 24시간 자동으로 광고 최적화, 평균 광고비 50% 절감",
        "price": {
            "original": "199,000원",
            "discounted": "99,000원",
            "period": "월",
        },
        "urgency": {
            "type": "quantity",
            "value": "선착순 100명",
            "bonus": "1:1 셋업 컨설팅 무료",
        },
        "style_preset": "minimal",
        "brand_colors": {
            "primary": "#2563EB",
            "secondary": "#60A5FA",
            "accent": "#F59E0B",
        },
    }


if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",
    )

    brief = create_sample_brief()
    run_pipeline(
        product_info=brief,
        output_dir="output",
        skip_images=True,
    )
