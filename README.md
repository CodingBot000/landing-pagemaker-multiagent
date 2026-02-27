# 상세페이지 자동 생성기 (Landing Page Generator)

AI 에이전트 팀이 제품/서비스 정보를 기반으로 **13개 섹션의 고전환 상세페이지**를 자동 생성합니다.

## 특징

- **5개 AI 에이전트** 협업 시스템
- **LLM 프로바이더 독립적** - OpenAI, Anthropic, Gemini 교체 가능
- **Gemini API**로 섹션별 이미지 생성
- **1200px 고정 너비**, 총 ~7,000px 높이
- **PNG/PDF** 출력 지원

## 파이프라인

```
[입력] 제품 정보
    ↓
[기획팀] 입력수집 → 리서치
    ↓
[카피팀] 13섹션 카피 생성
    ↓
[디자인팀] 스타일/컬러 결정
    ↓
[개발팀] Gemini 프롬프트 → 이미지 생성 → 스티칭
    ↓
[출력] 상세페이지 PNG/PDF
```

## 에이전트 구성

| 에이전트 | 단계 | 모델 티어 | 역할 |
|----------|------|-----------|------|
| `01-intake` | intake | light | 필수 정보 수집 |
| `02-research` | research | heavy | 타겟/페인포인트 분석 |
| `03-copy` | copy | heavy | 13섹션 카피라이팅 |
| `04-design-direction` | design | light | 스타일 프리셋 결정 |
| `05-prompt-generator` | prompt_gen | heavy | Gemini 이미지 프롬프트 |

모델은 `llm_config.json`에서 프로바이더별로 설정합니다.

## 13개 섹션 구조

| # | 섹션 | 높이 | 목적 |
|---|------|------|------|
| 01 | Hero | 800px | 첫인상, CTA |
| 02 | Pain | 600px | 공감 유발 |
| 03 | Problem | 500px | 원인 제시 |
| 04 | Story | 700px | Before→After |
| 05 | Solution | 400px | 제품 소개 |
| 06 | How It Works | 600px | 프로세스 |
| 07 | Social Proof | 800px | 후기/증거 |
| 08 | Authority | 500px | 신뢰 구축 |
| 09 | Benefits | 700px | 혜택/보너스 |
| 10 | Risk Removal | 500px | 환불/FAQ |
| 11 | Comparison | 400px | 최종 대비 |
| 12 | Target Filter | 400px | 적합성 체크 |
| 13 | Final CTA | 600px | 행동 유도 |

## 설치

```bash
# 의존성 설치
pip install -r requirements.txt

# 환경변수 설정
cp .env.example .env
# .env 파일에 사용할 프로바이더의 API 키 입력

# 프로바이더 설정 (선택)
# llm_config.json에서 provider와 models 수정
```

## 사용법

### Python 독립 실행 (권장)
```bash
# 샘플 데이터로 테스트
python run.py --sample

# 대화형 모드 (정보 직접 입력)
python run.py

# JSON 파일로 입력
python run.py --brief product.json

# 프로바이더 지정
python run.py --provider openai --sample

# LLM 호출 없이 구조만 확인
python run.py --dry-run --sample

# 이미지 생성 스킵 (카피/프롬프트만)
python run.py --skip-images --sample
```

### Claude Code에서 실행
```
사용자: 상세페이지 만들어줘
→ 에이전트가 필수 정보 질문
→ 자동으로 13섹션 생성
```

### 기존 방식 (직접 프롬프트)
```bash
# 하드코딩된 프롬프트로 직접 생성
python scripts/generate_page.py

# 이미지 스티칭만
python scripts/stitch_images.py output/sections output/final_page.png
```

## 파일 구조

```
landing-page-generator/
├── run.py                          # 메인 진입점 (CLI)
├── llm_config.json                 # LLM 프로바이더/모델 설정
├── .env.example                    # 환경변수 템플릿
├── SKILL.md                        # Claude Code용 오케스트레이터
├── prompt.md                       # 전체 설계 문서
├── agents/                         # AI 에이전트 프롬프트
│   ├── 01-intake.md
│   ├── 02-research.md
│   ├── 03-copy.md
│   ├── 04-design-direction.md
│   └── 05-prompt-generator.md
├── scripts/
│   ├── llm_provider.py            # LLM 프로바이더 유틸리티 (핵심)
│   ├── pipeline.py                # Python 오케스트레이터
│   ├── generate_page.py           # 직접 프롬프트 생성
│   ├── gemini_api.py              # Gemini 이미지 생성 API
│   └── stitch_images.py           # 이미지 스티칭
├── references/                     # 참조 문서
└── output/                         # 생성 결과물 (gitignore)
```

## 기술 스펙

- **이미지 너비**: 1200px (고정)
- **총 높이**: ~7,000px
- **API**: Gemini 3.0 Pro
- **스타일**: 실사 사진 (일러스트 금지)

## 섹션 수 조정

기본은 13개 전체 섹션을 생성하지만, 원하는 섹션만 골라서 생성할 수 있습니다.
설정은 `scripts/sections_config.py`에서 중앙 관리됩니다.

### 방법 1: CLI 옵션 (일회성)

```bash
# Hero + Solution + Final CTA 3개만 생성
python run.py --sample --sections 01_hero,05_solution,13_final_cta

# 빠른 테스트용 — Hero와 Final CTA만
python run.py --sample --sections 01_hero,13_final_cta

# 상단 5개 섹션만 (Hero ~ Solution)
python run.py --sample --sections 01_hero,02_pain,03_problem,04_story,05_solution

# dry-run으로 먼저 확인
python run.py --sample --dry-run --sections 01_hero,07_social_proof,13_final_cta
```

### 방법 2: 설정 파일 수정 (기본값 변경)

`scripts/sections_config.py`를 열어서 `ACTIVE_SECTIONS`를 수정합니다.

```python
# 전체 13개 사용 (기본값)
ACTIVE_SECTIONS = None

# 핵심 섹션 5개만 사용
ACTIVE_SECTIONS = [
    "01_hero",
    "05_solution",
    "07_social_proof",
    "09_benefits",
    "13_final_cta",
]

# 짧은 랜딩페이지 (7개)
ACTIVE_SECTIONS = [
    "01_hero",
    "02_pain",
    "05_solution",
    "06_how_it_works",
    "07_social_proof",
    "09_benefits",
    "13_final_cta",
]
```

### 사용 가능한 섹션 키 목록

| 키 | 섹션 | 높이 |
|----|------|------|
| `01_hero` | Hero (첫인상/CTA) | 800px |
| `02_pain` | Pain (공감 유발) | 600px |
| `03_problem` | Problem (원인 제시) | 500px |
| `04_story` | Story (Before→After) | 700px |
| `05_solution` | Solution (제품 소개) | 400px |
| `06_how_it_works` | How It Works (프로세스) | 600px |
| `07_social_proof` | Social Proof (후기/증거) | 800px |
| `08_authority` | Authority (신뢰 구축) | 500px |
| `09_benefits` | Benefits (혜택/보너스) | 700px |
| `10_risk_removal` | Risk Removal (환불/FAQ) | 500px |
| `11_comparison` | Comparison (최종 대비) | 400px |
| `12_target_filter` | Target Filter (적합성) | 400px |
| `13_final_cta` | Final CTA (행동 유도) | 600px |

## 라이선스

MIT License
