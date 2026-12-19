# Hermes Discord i18n — 테스트 봇 검증 전

Python 3.11 표준 라이브러리만 사용합니다. 기본 예시는 오프라인입니다. 온라인 적용·복구 및 다음 작업자용 검증 절차는 [HANDOFF.md](HANDOFF.md)를 참고하세요. `locales/en.json`과 `locales/ko.json`은 한 Hermes 설치에서 확인한 기본 명령어 68개와 옵션 48개의 설명을 담습니다. 버전과 설정에 따라 등록 목록은 달라질 수 있습니다. `examples/commands.json`은 이 중 두 명령어와 개인 명령어 예시만 담은 모의 입력입니다.

```sh
python3 -B i18n.py list
python3 -B i18n.py check
python3 -B i18n.py preview ko ja --output preview.json
python3 -B i18n.py preview ko ja --input preview.json
python3 -B -m unittest discover
```

`list`의 분모는 영어 템플릿의 설명 수입니다. `check`는 누락 번역과 병합 경고를 표시합니다. `preview`는 기본적으로 파일을 쓰지 않습니다. `--output`에는 새 파일 경로만 허용합니다. 첫 실행 기대값은 `/model`과 `/new`의 번역 4개, 두 번째는 0개입니다. `/qwen`은 개인 플러그인 예시로 대상이 아닙니다.

## 오프라인 적용 상태

`python3 -B i18n.py status ko --input preview.json`으로 미리보기 결과를 확인합니다. `--input`은 Discord 명령어 배열이며 생략하면 예시 파일만 검사합니다. `list`는 전체 팩의 번역 수를 표시하지만 `status`는 입력에 있는 기본 전역 명령어와 옵션만 집계합니다. 예시에서 한국어 대상은 3개입니다.

- `eligible`: 대상 설명 수
- `matching` / `pending`: 팩과 일치 / 추가 가능
- `untranslated`: 팩에 번역이 없음
- `conflicts` / `drift`: 기존 번역과 충돌 / 영어 원문 변경

`status ko --live`는 예외로 Discord에서 직접 조회하되 변경하지 않습니다. 미리보기 파일에는 입력의 다른 필드도 그대로 남으므로 공유하지 마세요.

## 언어 추가

`locales/en.json`은 기준 원문 전용입니다. `locales/ko.json`처럼 Discord 언어 코드와 파일명, `locale`을 맞추세요. 예: `fr.json` → `fr`. 미번역 항목은 빈 문자열 대신 키를 생략합니다. `options`에는 하위 경로를 `group/subcommand/option`처럼 적습니다. 기존 번역은 덮어쓰지 않습니다.

## 남은 작업

다른 Hermes 버전에서 원문과 명령어 목록을 대조해야 합니다. API 적용·복구의 테스트 봇 검증과 배포 준비가 필요합니다. 실제 봇 등록 파일이나 인증 정보는 이 폴더에 넣지 마세요.
