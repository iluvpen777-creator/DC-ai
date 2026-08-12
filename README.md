# DC Road AI

신뢰 가능한 교통안전 AI 시스템

- Prediction AI: 교통사고 건수 예측
- DC AI: 예측 신뢰성 검증 후 SAFE / WARNING / HUMAN_REVIEW 상태 결정
- Human-in-the-loop: 위험/불확실 상황에서 자동판단 중단

## 1) 프로젝트 구조

- `app/main.py`: FastAPI 앱
- `app/api/routes.py`: API 라우트
- `app/services/data_service.py`: 데이터 로드/프로파일/스키마 검증
- `app/ml/training.py`: 모델 학습 및 평가
- `app/ml/dc_ai.py`: DC AI Score 계산
- `app/static`, `app/templates`: 웹 UI
- `config/project_config.yaml`: 데이터 경로/컬럼 매핑/임계값 설정
- `scripts/generate_demo_data.py`: 데모 데이터 생성(시연용)

## 2) 데이터 준비

### 공공데이터 사용 원칙

1. data.go.kr에서 교통사고 데이터 다운로드
2. 기본 샘플은 `data/raw/CarAccident.xlsx`를 사용합니다. (CSV/XLSX 모두 지원)
3. 실제 컬럼명 확인 후 `config/project_config.yaml`의 `schema.column_mapping`, `target_column`, `time_column` 설정
4. 데이터 출처/라이선스 확인

화면에는 항상 데이터 출처가 표시됩니다.

## 3) 실행 방법

```bash
pip install -r requirements.txt
uvicorn app.main:app --reload
```

브라우저: http://127.0.0.1:8000

## 4) API

- `GET /api/profile`: 컬럼/타입/결측/중복/이상치/기간/지역범위 점검
- `POST /api/config/mapping`: 실제 컬럼명 매핑 저장
- `POST /api/train`: 시계열 분할 기반 모델 학습
- `POST /api/predict`: Prediction + DC 실행
- `GET /api/model/report`: 회귀/분류/Calibration 평가 결과
- `GET /api/trends`: 월/요일/시간/지역 추이

## 5) DC Score 의미

DC Score는 "정확도 확률"이 아닙니다.
다음 요소를 종합한 "자동판단 신뢰 점수"입니다.

- Data Quality
- Training Coverage
- OOD
- Stability
- Calibration

### 5.1 판단 기준식

DC AI는 다음과 같은 방식으로 각 지표를 계산합니다.

- Data Quality Score

$$
Q = \mathrm{clip}(100 - r_{missing} \times 100 - n_{range\_error} \times 15)
$$

여기서 $r_{missing}$는 결측 셀 비율, $n_{range\_error}$는 입력값이 학습 범위를 벗어난 수입니다.

- Training Coverage Score

$$
C = \mathrm{clip}(100 - d_{weak} \times 20 - \mathbf{1}_{\{combo\_count < 20\}} \times 20)
$$

여기서 $d_{weak}$는 학습 데이터에서 충분한 빈도(기본 기준 20개) 이하로 나타난 특성 수입니다. 또한 지역-요일-도로형태 조합의 학습 수가 20개 미만이면 추가 감점을 부여합니다.

- OOD Score

$$
O = \mathrm{clip}\left(\frac{s_{raw} - s_{min}}{s_{max} - s_{min}} \times 100\right)
$$

여기서 $s_{raw}$는 입력이 학습 분포로부터 얼마나 멀리 있는지 나타내는 점수이고, $s_{min}, s_{max}$는 학습 데이터의 OOD 점수 범위입니다.

- Stability Score

$$
S = \mathrm{clip}(100 - \mathrm{rel\_var} \times 200)
$$

여기서 $
\mathrm{rel\_var} = \frac{\sigma(pred)}{\max(|\mu(pred)|, 10^{-6})}
$ 입니다. 입력이 아주 작은 변화에도 예측이 크게 흔들리면 점수가 낮아집니다.

- Calibration Score

$$
L = \mathrm{clip}(100 - \min(1, Brier) \times 100)
$$

여기서 Brier score가 낮을수록 예측 확률의 보정이 잘 되어 있음을 의미합니다.

- 최종 DC Score

$$
DC = \mathrm{clip}(Q \times w_Q + C \times w_C + O \times w_O + S \times w_S + L \times w_L)
$$

기본 가중치는 다음과 같습니다.

- Data Quality: 0.25
- Training Coverage: 0.20
- OOD: 0.20
- Stability: 0.20
- Calibration: 0.15

기본 임계값:

- 90~100: SAFE
- 70~89: WARNING
- 0~69: HUMAN_REVIEW

임계값은 `config/project_config.yaml`에서 조정 가능합니다.

## 6) 안전 고지

본 시스템은 공공데이터 기반 연구/예측 도구입니다.
실제 도로 안전을 보장하지 않으며, 기관/전문가의 판단을 대체하지 않습니다.

## 7) Python / R 역할 분리

- Python: 모델 학습, API, DC 엔진, 웹 백엔드
- R: 통계 검증 보조 (예: Calibration 시각 점검)

`r/dc_ai_validation.R` 참고.
