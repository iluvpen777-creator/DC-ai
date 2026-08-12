# 공공데이터 수집 가이드

1. data.go.kr에서 교통사고 관련 CSV/XLSX를 다운로드합니다.
2. 파일을 data/raw/traffic_accident_data.csv 로 저장합니다.
3. 컬럼명을 확인한 뒤 config/project_config.yaml의 schema.column_mapping과 target_column을 설정합니다.
4. /api/profile 또는 scripts/train_model.py 실행 전 반드시 데이터 이용조건(라이선스)을 확인합니다.

권장 데이터 예시:
- 한국도로교통공단 교통사고 통계(월/요일/시간/지역/도로형태 포함)
