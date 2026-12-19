# 작업 인수인계 — Hermes Discord 설명 번역

## 대화형 설치와 제거

`install.sh`와 `uninstall.sh`는 `setup_i18n.py`를 호출한다. 봇 확인, 언어 선택, 프리뷰, 최종 확인, 서비스 설치를 테스트하려면 `python3 -B -m unittest test_setup_i18n`을 실행한다. 설치기는 기존 CLI의 API와 상태 파일을 공유한다. 실제 봇 테스트 시에는 [대화형 설치](README.ko.md#대화형-설치)를 참조한다.

## 다음 작업자가 먼저 볼 것

대상은 Linux, Python 3.11 표준 라이브러리, Discord 전역 슬래시 명령어(type 1)다. Hermes 소스와 봇의 기본 설명, 이름, 권한, 입력값을 수정하지 않는다. **운영 봇에 적용하거나 자동 동기화를 켜는 일은 별도 승인 대상이다.** 이 문서만으로도 작업을 이어갈 수 있다. 로컬 기획서와 백업은 저장소에 포함하지 않는다.

- `locales/en.json`: 한 설치의 등록 원문 기준. `/model`은 `Show or change the model`. 원문이 달라지면 검토 전까지 해당 설명만 건너뛴다.
- `locales/ko.json`: 명령어 68개와 옵션 48개. 백업 번역 65개를 유지하고 51개 보완. 수치는 버전마다 달라질 수 있다. `ja.json`은 부분 번역이다.
- `i18n.py`: 팩 검색·검사, 오프라인 미리보기, 상태 조회 및 온라인 명령 진입점. `merge.py`는 오프라인 순수 병합. `live.py`는 이미 쓴 값과 사용자가 쓴 값을 구분하기 위해 별도 변경 계획을 만든다. 두 경로의 대상 조건을 함께 테스트한다.
- `discord_api.py`: Discord v10 인증, 전체 지역화 조회, 단일 명령 PATCH, 요청 제한 처리 담당. API 계약은 [공식 문서](https://docs.discord.com/developers/interactions/application-commands) 확인.
- `export_descriptions.py`: 로컬 백업에서 en/ko 설명을 추출하는 보조 도구. 출력은 두 팩을 담은 객체이며 `--input`용 배열이 아니다. `/qwen`만 명시적으로 제외하므로 다른 개인 플러그인 및 민감한 설명은 직접 검토해야 한다. 백업·토큰·운영 ID·상태 파일은 커밋 금지.

## 오프라인 재현

저장소 루트에서 `python3 -B -m unittest discover -v` 실행. `python3 -B i18n.py list`는 팩 전체, `python3 -B i18n.py status ko`는 작은 예시의 대상 3개만 보여준다. `preview ko ja`는 2개 명령, 4개 필드가 바뀌고 결과 파일로 재시도하면 0건이어야 한다. `test_catalog.py`는 전체 경로를, `test_live.py`는 모의 API의 부분 실패·응답 유실·수동 변경·제거를 검사한다. 이 결과는 실제 Discord 적용 증거가 아니다.

## 테스트 봇에서 이어서 할 일

1. 운영과 분리된 테스트 앱에 Hermes 전역 명령 등록을 마치고 기존 동기화 작업이 없음을 확인한다. 테스트 봇 계정의 `DISCORD_BOT_TOKEN`만 사용한다. 환경변수가 `--hermes-home` 아래 `.env`보다 우선하므로 다른 토큰이 이미 설정된 셸은 사용하지 않는다. 토큰을 채팅이나 명령행에 쓰지 않는다.
2. 아래는 **테스트 봇 전용** 순서다. `TEST_HOME`은 테스트 전용 Hermes 홈, `TEST_ID`는 별도로 확인한 테스트 앱 ID다. 미리보기의 앱과 일치하지 않으면 중단한다. `--dry-run`도 Discord 조회는 수행한다.

```sh
python3 -B i18n.py --hermes-home "$TEST_HOME" status ko --live
python3 -B i18n.py --hermes-home "$TEST_HOME" install ko --dry-run
python3 -B i18n.py --hermes-home "$TEST_HOME" install ko --app-id "$TEST_ID"
python3 -B i18n.py --hermes-home "$TEST_HOME" install ja --dry-run
python3 -B i18n.py --hermes-home "$TEST_HOME" install ja --app-id "$TEST_ID"
python3 -B i18n.py --hermes-home "$TEST_HOME" sync --dry-run
python3 -B i18n.py --hermes-home "$TEST_HOME" remove ko --dry-run
python3 -B i18n.py --hermes-home "$TEST_HOME" remove ko --app-id "$TEST_ID"
python3 -B i18n.py --hermes-home "$TEST_HOME" uninstall --app-id "$TEST_ID"
```

3. 적용 전·후·제거 후의 전체 지역화 응답을 안전한 장소에서 대조한다. 한국어·일본어·기본 언어 UI, 기존 다른 언어와 옵션 순서·선택지 유지, 수동 수정 보존을 확인한다. 명령어 버전은 바뀔 수 있다. 봇 재등록 후 설명이 지워졌을 때의 정책도 확인한다.

## 장애 대응과 남은 제약

- 같은 Hermes 홈을 계속 사용한다. `discord-i18n/<앱ID>.json`에 설치 언어, 필드별 이전값과 마지막 적용값, 진행 중 요청이 있다. 파일 권한 0600. 지우면 복구 근거를 잃는다. `uninstall`은 도구가 작성한 번역을 제거하며 프로그램이나 기록 파일은 삭제하지 않는다.
- 쓰기 직전 재조회, 로컬 잠금, 요청 전 기록, 응답 후 재조회 검증을 사용한다. 서버와의 트랜잭션은 아니다. 다른 호스트나 외부 동기화 도구의 동시 쓰기는 금지한다. 옵션은 전체 배열을 보내므로 다른 필드도 검증한다.
- 중단 시 같은 작업을 `--dry-run`으로 먼저 확인하고 같은 앱 ID로 재실행한다. 기록과 현재 값이 다르면 덮어쓰지 않는다. 누락된 명령이나 확인 불가한 진행 기록은 상태를 백업하고 수동 검토한다. 경고 종료 시 일부 명령은 반영됐을 수 있다.
- 자동 재등록으로 번역이 사라진 경우와 사람이 지운 경우를 구분할 수 없어 보수적으로 충돌 처리한다. 선택형 복구는 `sync --repair-missing`과 [사용자 타이머](README.ko.md#linux-자동-복구-선택-설정)로 지원한다. 버전별 명령 추출, 확장팩, 패키징, 라이선스와 CI는 후속 범위다. 별도 테스트 봇 검증 전에는 운영 준비 완료로 간주하지 않는다.
