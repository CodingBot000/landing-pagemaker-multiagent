"""
상세페이지 생성기 - 메인 진입점

사용법:
  python run.py                      # 대화형 모드 (정보 입력)
  python run.py --sample             # 샘플 데이터로 테스트
  python run.py --brief brief.json   # JSON 파일로 입력
  python run.py --provider openai    # 프로바이더 지정
  python run.py --dry-run            # LLM 호출 없이 프롬프트만 생성
"""

import argparse
import json
import logging
import sys
from pathlib import Path

# 프로젝트 루트 추가
PROJECT_ROOT = Path(__file__).parent
sys.path.insert(0, str(PROJECT_ROOT))


def interactive_brief() -> dict:
    """대화형으로 제품 정보를 수집한다."""
    print("\n=== 상세페이지 생성기 ===")
    print("제품/서비스 정보를 입력해주세요.\n")

    brief = {}

    brief["product_name"] = input("1. 제품/서비스명: ").strip()
    brief["one_liner"] = input("2. 한 줄 설명: ").strip()
    brief["target_audience"] = input("3. 타겟 고객 (구체적으로): ").strip()
    brief["main_problem"] = input("4. 타겟의 핵심 문제/고민: ").strip()
    brief["key_benefit"] = input("5. 핵심 혜택/결과: ").strip()

    # 가격
    original = input("6. 정가 (예: 199,000원): ").strip()
    discounted = input("   할인가 (없으면 Enter): ").strip()
    brief["price"] = {
        "original": original,
        "discounted": discounted or original,
        "period": input("   기간 (월/년/1회, 없으면 Enter): ").strip() or "1회",
    }

    # 긴급성
    urgency_value = input("7. 한정 요소 (예: 선착순 100명): ").strip()
    bonus = input("   보너스 (없으면 Enter): ").strip()
    brief["urgency"] = {
        "type": "quantity",
        "value": urgency_value or "한정 수량",
        "bonus": bonus,
    }

    # 스타일
    print("\n   스타일 프리셋:")
    print("   1) minimal - 깔끔, 신뢰감")
    print("   2) sales - 긴급성, 에너지")
    print("   3) premium - 고급, 품격")
    print("   4) community - 친근, 따뜻함")
    style_choice = input("8. 스타일 선택 (1-4, 기본 1): ").strip()
    style_map = {"1": "minimal", "2": "sales", "3": "premium", "4": "community"}
    brief["style_preset"] = style_map.get(style_choice, "minimal")

    # 브랜드 컬러
    primary = input("9. 메인 컬러 (hex, 기본 #2563EB): ").strip()
    brief["brand_colors"] = {
        "primary": primary or "#2563EB",
        "secondary": "#60A5FA",
        "accent": "#F59E0B",
    }

    print("\n--- 입력 완료 ---")
    return brief


def main():
    parser = argparse.ArgumentParser(
        description="상세페이지 자동 생성기",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
예시:
  python run.py --sample                      # 샘플로 테스트
  python run.py --sample --dry-run            # 구조만 확인
  python run.py --sample --skip-images        # 카피/프롬프트만 생성
  python run.py --brief product.json          # JSON 파일 사용
  python run.py --provider openai --sample    # OpenAI 사용
        """,
    )

    parser.add_argument(
        "--provider",
        choices=["openai", "anthropic", "gemini"],
        help="LLM 프로바이더 (기본: llm_config.json 참조)",
    )
    parser.add_argument(
        "--sample", action="store_true", help="샘플 brief으로 테스트"
    )
    parser.add_argument(
        "--brief", type=str, help="제품 정보 JSON 파일 경로"
    )
    parser.add_argument(
        "--skip-images", action="store_true", help="이미지 생성 스킵 (카피/프롬프트만)"
    )
    parser.add_argument(
        "--dry-run", action="store_true", help="LLM 호출 없이 구조만 확인"
    )
    parser.add_argument(
        "--output-dir", type=str, default="output", help="출력 디렉토리 (기본: output)"
    )
    parser.add_argument(
        "--mode",
        choices=["pipeline", "direct"],
        default="pipeline",
        help="생성 모드: pipeline(LLM 에이전트) 또는 direct(하드코딩 프롬프트)",
    )
    parser.add_argument(
        "--verbose", "-v", action="store_true", help="상세 로그 출력"
    )
    parser.add_argument(
        "--sections",
        type=str,
        help="활성 섹션 지정 (콤마 구분, 예: 01_hero,05_solution,13_final_cta)",
    )

    args = parser.parse_args()

    # 로깅 설정
    log_level = logging.DEBUG if args.verbose else logging.INFO
    logging.basicConfig(
        level=log_level,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )

    # 프로바이더 오버라이드
    if args.provider:
        import os
        os.environ["LLM_PROVIDER"] = args.provider

    # 활성 섹션 설정
    if args.sections:
        from scripts.sections_config import set_active_sections, get_section_keys
        keys = [k.strip() for k in args.sections.split(",")]
        set_active_sections(keys)
        print(f"Active sections: {get_section_keys()}")

    # Brief 결정
    brief = None
    if args.sample:
        from scripts.pipeline import create_sample_brief
        brief = create_sample_brief()
        print("Using sample brief...")
    elif args.brief:
        brief_path = Path(args.brief)
        if not brief_path.exists():
            print(f"Error: File not found - {args.brief}")
            sys.exit(1)
        with open(brief_path, "r", encoding="utf-8") as f:
            brief = json.load(f)
        print(f"Brief loaded from: {args.brief}")
    else:
        brief = interactive_brief()

    # 실행
    if args.mode == "pipeline":
        from scripts.pipeline import run_pipeline

        result = run_pipeline(
            product_info=brief,
            output_dir=args.output_dir,
            skip_images=args.skip_images,
            dry_run=args.dry_run,
        )
    else:
        from scripts.generate_page import generate_landing_page

        result = generate_landing_page(
            brief=brief,
            output_dir=args.output_dir,
            skip_generation=args.skip_images,
        )

    if result:
        print(f"\nSuccess! Output: {result}")
    elif args.dry_run:
        print("\nDry run completed successfully.")
    else:
        print("\nFailed to generate landing page.")
        sys.exit(1)


if __name__ == "__main__":
    main()
