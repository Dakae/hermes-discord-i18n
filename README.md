# Hermes Discord i18n — 오프라인 시제품

Python 3.11 표준 라이브러리만 사용합니다. Discord에 연결하거나 인증 정보를 읽지 않습니다. `examples/commands.json`과 영어 문구는 실험용이며 전체 Hermes 명령어 목록이 아닙니다.

```sh
python3 -B i18n.py list
python3 -B i18n.py check
python3 -B i18n.py preview ko ja --output preview.json
python3 -B i18n.py preview ko ja --input preview.json
python3 -B -m unittest discover
```

`list`의 분모는 영어 템플릿의 설명 수입니다. `check`는 누락 번역과 병합 경고를 표시합니다. `preview`는 기본적으로 파일을 쓰지 않습니다. `--output`에는 새 파일 경로만 허용합니다. 첫 실행 기대값은 `/model`과 `/new`의 번역 4개, 두 번째는 0개입니다. `/qwen`은 개인 플러그인 예시로 대상이 아닙니다.

## 언어 추가

`locales/en.json`은 기준 원문 전용입니다. `locales/ko.json`처럼 Discord 언어 코드와 파일명, `locale`을 맞추세요. 예: `fr.json` → `fr`. 미번역 항목은 빈 문자열 대신 키를 생략합니다. `options`에는 하위 경로를 `group/subcommand/option`처럼 적습니다. 기존 번역은 덮어쓰지 않습니다.

## 남은 작업

2단계: Hermes 버전별 기본 명령어와 비식별 한국어 번역 대조 및 전체 팩 작성. 이후 설치 상태 관리, API 적용과 복구, 테스트 봇 검증 및 배포 준비가 필요합니다. 실제 봇 등록 파일이나 인증 정보는 이 폴더에 넣지 마세요.
