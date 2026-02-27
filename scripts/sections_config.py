"""
섹션 설정 중앙 관리 모듈

모든 섹션 정의와 활성 섹션 제어를 이 파일 하나로 관리합니다.
섹션 수를 변경하려면 ACTIVE_SECTIONS만 수정하세요.
"""

# ─────────────────────────────────────────────
# 원본 섹션 정의 (수정 금지, 참조용으로 보존)
# ─────────────────────────────────────────────
ALL_SECTIONS = [
    {"key": "01_hero",          "height": 800, "filename": "01_hero.png"},
    {"key": "02_pain",          "height": 600, "filename": "02_pain.png"},
    {"key": "03_problem",       "height": 500, "filename": "03_problem.png"},
    {"key": "04_story",         "height": 700, "filename": "04_story.png"},
    {"key": "05_solution",      "height": 400, "filename": "05_solution.png"},
    {"key": "06_how_it_works",  "height": 600, "filename": "06_how_it_works.png"},
    {"key": "07_social_proof",  "height": 800, "filename": "07_social_proof.png"},
    {"key": "08_authority",     "height": 500, "filename": "08_authority.png"},
    {"key": "09_benefits",      "height": 700, "filename": "09_benefits.png"},
    {"key": "10_risk_removal",  "height": 500, "filename": "10_risk_removal.png"},
    {"key": "11_comparison",    "height": 400, "filename": "11_comparison.png"},
    {"key": "12_target_filter", "height": 400, "filename": "12_target_filter.png"},
    {"key": "13_final_cta",     "height": 600, "filename": "13_final_cta.png"},
]

# ─────────────────────────────────────────────
# 활성 섹션 설정 (실제 사용되는 섹션)
# ─────────────────────────────────────────────
# 비어있으면([]) ALL_SECTIONS 전체를 사용
# 내용이 있으면 여기 있는 섹션만 사용
#
# 예: 3개만 생성하고 싶으면 아래처럼 수정
# ACTIVE_SECTIONS = [
#     {"key": "01_hero",          "height": 800, "filename": "01_hero.png"},
#     {"key": "06_how_it_works",  "height": 600, "filename": "06_how_it_works.png"},
#     {"key": "13_final_cta",     "height": 600, "filename": "13_final_cta.png"},
# ]
ACTIVE_SECTIONS = [
      {"key": "01_hero",          "height": 800, "filename": "01_hero.png"},
    {"key": "02_pain",          "height": 600, "filename": "02_pain.png"},
  
]


def get_active_sections():
    """활성 섹션 리스트 반환. ACTIVE_SECTIONS가 비어있으면 ALL_SECTIONS 사용."""
    if ACTIVE_SECTIONS:
        return ACTIVE_SECTIONS[:]
    return ALL_SECTIONS[:]


def get_section_heights():
    """활성 섹션의 {key: height} 딕셔너리"""
    return {s["key"]: s["height"] for s in get_active_sections()}


def get_section_filenames():
    """활성 섹션의 파일명 리스트"""
    return [s["filename"] for s in get_active_sections()]


def get_section_keys():
    """활성 섹션의 키 리스트"""
    return [s["key"] for s in get_active_sections()]


def get_section_count():
    """활성 섹션 수"""
    return len(get_active_sections())


def set_active_sections(keys):
    """런타임에 활성 섹션 변경 (CLI에서 호출). 키 리스트를 받아 ALL_SECTIONS에서 매칭."""
    global ACTIVE_SECTIONS
    if keys is not None and len(keys) > 0:
        all_map = {s["key"]: s for s in ALL_SECTIONS}
        invalid = [k for k in keys if k not in all_map]
        if invalid:
            print(f"Warning: Invalid section keys ignored: {invalid}")
            print(f"Valid keys: {sorted(all_map.keys())}")
        ACTIVE_SECTIONS = [all_map[k] for k in keys if k in all_map]
    else:
        ACTIVE_SECTIONS = []
