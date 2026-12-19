# Hermes Discord i18n

[English](README.md) · **한국어**

Hermes Agent가 Discord에 등록한 전역 슬래시 명령어와 입력 옵션의 설명을 사용자 언어에 맞게 표시합니다. 명령어는 그대로 입력하면 됩니다. Hermes 소스 수정, 번역 API, 별도 상주 서비스가 필요 없습니다.

| 명령어 | 기본 설명 | 한국어 표시 |
| --- | --- | --- |
| `/model` | Show or change the model | 현재 AI 모델 확인 또는 변경 |
| `/new` | Start a new conversation | 새 대화 시작 |
| `/stop` | Stop the running Hermes agent | 실행 중인 Hermes 에이전트 중지 |

[Discord의 다국어 기능](https://docs.discord.com/developers/interactions/application-commands#localization)을 사용하는 독립 CLI입니다. 명령어 이름, 입력값, 권한, 봇 답변은 그대로 유지합니다. 특정 서버에만 등록한 명령어는 대상에서 제외합니다.

## 대화형 설치

Linux와 Python 3.11 이상에서 Hermes를 실행하는 사용자로 진행하세요. 기본 프로필은 `~/.hermes/.env`의 Discord 봇 토큰을 사용합니다. 환경변수 `DISCORD_BOT_TOKEN`이 있으면 우선합니다. 별도 패키지 설치나 관리자 권한은 필요 없습니다.

```sh
git clone https://github.com/Dakae/hermes-discord-i18n.git
cd hermes-discord-i18n
./install.sh
```

1. 표시된 Hermes 홈과 Discord 앱 이름 및 ID를 확인합니다. 봇이 다르면 Ctrl+C로 취소하세요.
2. 언어 번호 또는 코드(예: `ko`)를 입력합니다. 숫자는 해당 언어팩의 번역 수와 전체 카탈로그 항목 수입니다.
3. 자동 복구를 원하는 경우에만 `y`를 입력합니다. 기본값은 수동입니다. 이미 켠 타이머는 이 단계에서 끄지 않습니다.
4. 미리보기와 경고를 확인하고 `y`로 적용합니다. 모든 서버의 전역 명령에 적용되며 API에서 번역 일치 수를 다시 확인합니다. 실제 봇의 등록 항목 수는 카탈로그와 다를 수 있습니다.

| 작업 | 저장소 루트에서 실행 |
| --- | --- |
| 누락된 관리 번역만 복구 | `./install.sh --repair` |
| 번역은 두고 자동 복구만 끄기 | `./install.sh --disable-auto` |
| 관리하는 모든 언어 제거 및 기본 프로필 타이머 중지 | `./uninstall.sh` |
| 다른 프로필에 수동 설치 | `./install.sh --hermes-home /path/to/profile` |

자동 복구는 기본 홈, 동일한 `.env` 토큰, systemd 사용자 관리자와 /usr/bin/python3 3.11 이상이 필요합니다. 조건에 맞지 않으면 수동 설치가 가능합니다. [자동 복구 조건](#linux-자동-복구-선택-설정)을 먼저 확인하세요. 타이머는 모든 설치 언어에 적용됩니다. 등록 시간 초과나 실패 시 자동 적용은 보류됩니다. 이때 Hermes 등록 작업 종료를 확인한 후 `--repair`로 직접 복구할 수 있습니다.

종료 코드 1은 검토 경고입니다. 사라진 명령의 기록을 보존하면 현재 번역이 모두 일치해도 경고가 남습니다. 제거할 때도 추적 기록, 소스, 공유 실행 파일과 systemd 템플릿은 보존합니다. 수정한 템플릿은 덮어쓰지 않습니다. 업데이트는 변경 내용을 검토한 뒤 `./install.sh`에서 자동 복구를 다시 선택하세요.

## 토큰 없이 먼저 체험하기

**Linux와 Python 3.11 이상**을 사용하세요. Python 표준 라이브러리만 사용하며 아래 예시는 Discord에 접속하지 않습니다.

```sh
git clone https://github.com/Dakae/hermes-discord-i18n.git
cd hermes-discord-i18n
python3 i18n.py list
python3 i18n.py preview ko ja --output preview.json
python3 i18n.py preview ko ja --input preview.json
```

[예시 파일](examples/commands.json)에서는 처음에 **명령어 2개의 설명 4개**가 바뀌고, 그 결과를 다시 입력하면 변경이 **0건**입니다. 기존 프랑스어 번역과 개인 명령어 `/qwen`은 유지됩니다. `--output`에는 매번 새 파일명을 지정하세요.

| 언어팩 | 기본 목록 기준 수록 범위 |
| --- | --- |
| [영어](locales/en.json) | 명령어 68개와 옵션 48개의 기준 원문 |
| [한국어](locales/ko.json) | 설명 116/116개 |
| [일본어](locales/ja.json) | 설명 1/116개, `/model` 번역 예시 |

`list`는 전체 언어팩을 집계합니다. `status`는 선택한 봇이나 입력 파일에서 기본 목록과 일치하는 명령어와 옵션만 집계합니다. Hermes 버전과 설정에 따라 실제 등록 수는 달라집니다.

## 내 봇에 한국어 적용하기

**전역 명령어 변경은 봇을 사용하는 모든 서버에 반영됩니다.** 테스트 봇에서 먼저 확인하세요. Hermes가 명령어 등록을 마친 뒤 진행하고, 적용 중에는 다른 명령어 동기화 작업을 실행하지 마세요.

### 1. 변경 없이 대상 확인하기

CLI는 환경변수 `DISCORD_BOT_TOKEN`을 먼저 확인하고, 값이 없으면 Hermes 홈의 `.env`를 읽습니다. 기본 홈은 `$HERMES_HOME` 또는 `~/.hermes`입니다. 다른 프로필을 쓰려면 매번 하위 명령 앞에 `--hermes-home /path/to/profile`을 넣으세요. 이때도 환경변수의 토큰이 우선합니다. 토큰은 명령행, 로그, 이슈에 남기지 마세요.

```sh
python3 i18n.py status ko --live
python3 i18n.py install ko --dry-run
```

표시된 앱 이름과 ID가 적용하려는 Discord 앱과 일치하는지 확인하고, 변경 목록과 경고를 검토하세요. `status`에 `--live`나 `--input`을 생략하면 오프라인 예시 파일을 읽습니다.

### 2. 적용하고 확인하기

아래 첫 두 줄을 실행하면 셸이 입력을 기다립니다. **숫자로 된 애플리케이션 ID**를 입력하고 나머지 명령을 실행하세요. 이후에도 같은 셸과 Hermes 홈을 사용하세요.

```sh
printf 'Discord application ID: '
read -r APP_ID
```

같은 셸에서 설치와 확인을 진행합니다.

```sh
python3 i18n.py install ko --app-id "$APP_ID"
python3 i18n.py status ko --live
python3 i18n.py sync --dry-run
```

번역이 모두 일치하면 `matching`과 `eligible`이 같고 동기화 미리보기의 변경 건수는 0입니다. Discord 표시 언어를 한국어로 설정하고 `/model`을 입력해 화면에서도 확인할 수 있습니다.

| 상태 | 의미 |
| --- | --- |
| `pending` | 추가할 수 있는 번역 |
| `untranslated` | 언어팩에 번역이 없는 항목 |
| `conflicts` | 기존 번역과 언어팩의 값이 다른 항목 |
| `drift` | 등록된 원문이 기준 원문과 달라 건너뛴 항목 |

실제 Discord 봇 한 대에서 **명령어 67개와 옵션 47개**의 한국어 설치, 제거, 재설치를 API 응답으로 검증했습니다. 해당 봇에는 기본 목록 중 명령어 하나가 등록돼 있지 않았습니다. 다른 Hermes 버전과 Discord 클라이언트별 화면은 별도 확인이 필요합니다.

## 갱신 및 원상복구

`<Hermes 홈>/discord-i18n/<앱 ID>.json`에 이 도구가 변경한 항목과 복구에 필요한 값이 기록됩니다. **프로젝트 폴더를 교체해도 이 파일은 유지하세요.** 백업은 비공개로 보관하세요.

| 작업 | 미리보기 | 검토 후 적용 |
| --- | --- | --- |
| 설치한 언어팩 갱신 | `python3 i18n.py sync --dry-run` | `python3 i18n.py sync --app-id "$APP_ID"` |
| 한국어 제거 | `python3 i18n.py remove ko --dry-run` | `python3 i18n.py remove ko --app-id "$APP_ID"` |
| 도구가 적용한 모든 번역 제거 | `python3 i18n.py uninstall --dry-run` | `python3 i18n.py uninstall --app-id "$APP_ID"` |

- 기존 수동 번역은 보존합니다. 영어 원문이 달라지면 해당 설명을 건너뜁니다. 설치 후 사용자가 수정한 값은 제거할 때도 유지합니다.
- Discord 요청 제한으로 전체 적용에 몇 분이 걸릴 수 있습니다. 명령어별로 저장하므로 중단되거나 경고가 발생해도 일부는 이미 반영됐을 수 있습니다. 같은 홈과 앱 ID에서 동일 작업을 먼저 `--dry-run`으로 확인한 뒤 재시도하세요. 기록된 명령어가 사라졌다면 상태 파일을 보존하고 원인을 먼저 확인하세요.
- `uninstall` 후에도 프로그램 파일과 로컬 기록은 남습니다.

## 누락된 번역 복구

실제 봇 미리보기에서 확인한 앱 ID를 사용하세요. 기본 동기화는 관리 중인 번역이 지워지면 충돌로 처리합니다. **복구 모드는 의도적으로 지운 번역도 되살리므로** 미리보기부터 확인하세요.

```sh
python3 i18n.py sync --repair-missing --dry-run --app-id "$APP_ID"
python3 i18n.py sync --repair-missing --app-id "$APP_ID"
python3 i18n.py status ko --live
```

설치된 팩에서 이전 적용 기록이 있고 영어 원문이 일치하는 누락 항목만 복구합니다. 원문 기록이 없는 구버전 상태 파일은 영어 카탈로그를 기준으로 비교합니다. 명령어 ID가 바뀌면 이름·언어·전체 옵션 경로가 일치하는 사라진 ID가 하나일 때만 복구합니다. 현재 번역이 있으면 유지합니다. 원문 변경, 신규 항목, 번역 누락, 사라진 경로는 출력에서 검토하세요. 신규 번역과 언어팩 갱신은 일반 동기화로 따로 미리 보세요.

### Linux 자동 복구 선택 설정

기본 홈의 `~/.hermes/.env`에 봇 토큰이 있고 Hermes가 **safe** 방식으로 등록하며 systemd 사용자 서비스가 동작하는 환경용입니다. 검토한 저장소에서 실행하세요. 업데이트 후에는 파일 복사를 다시 진행하세요. 타이머는 Hermes를 재시작하지 않습니다.

```sh
: "${APP_ID:?Set APP_ID to the verified numeric Discord application ID}"
dest="$HOME/.local/share/hermes-discord-i18n"
install -d -m 700 "$dest/locales" "$HOME/.config/systemd/user"
install -m 600 i18n.py live.py discord_api.py merge.py "$dest/"
install -m 600 locales/*.json "$dest/locales/"
install -m 600 systemd/hermes-discord-i18n@.* "$HOME/.config/systemd/user/"
systemctl --user daemon-reload
systemctl --user enable --now "hermes-discord-i18n@$APP_ID.timer"
journalctl --user -u "hermes-discord-i18n@$APP_ID.service" -n 30
```

5분마다 `~/.hermes/gateway/discord_command_sync_state.json`에서 해당 앱의 등록 성공 기록을 확인합니다. 성공 후 60초가 지나야 실행하며 기록 부재, 시간 초과, 등록 진행 중, 요청 제한 중에는 보류합니다. bulk·off 정책에서는 새 safe 성공 기록이 생기지 않습니다. 최초 실행은 기존 성공 기록도 처리할 수 있습니다. 검토 경고가 있는 경우(종료 코드 1)도 성공 기록별로 한 번만 처리합니다. 로그를 검토하고 위 수동 미리보기로 다시 확인하세요. 해당 파일 형식을 지원하지 않는 버전에서는 수동으로 사용하세요. 제거 또는 수동 작업 전에는 다음 명령으로 예약 실행을 중지하세요.


```sh
systemctl --user disable --now "hermes-discord-i18n@$APP_ID.timer"
```

## 새 언어 추가하기

CLI가 지원하는 [Discord 언어 코드](https://docs.discord.com/developers/reference#locales)로 `locales/<코드>.json`을 만드세요. 키는 [영어 원문](locales/en.json)과 맞춥니다. 아래는 명령어 하나만 번역한 `locales/fr.json` 예시입니다.

```json
{
  "locale": "fr",
  "language": "Français",
  "commands": {
    "new": { "description": "Démarrer une nouvelle conversation" }
  }
}
```

설명은 1~100자로 작성하고 미번역 키는 생략하세요. 중첩 옵션은 `group/subcommand/option`처럼 경로를 씁니다. 저장소 루트에서 아래 명령으로 검사하세요. 부분 번역된 팩은 누락 항목이 표시됩니다.

```sh
python3 i18n.py check
python3 -m unittest discover
```

봇 등록 정보, 인증 정보, 상태 파일은 커밋하지 마세요. 미리보기 결과에도 입력 파일의 메타데이터가 남습니다.

## 라이선스

[MIT](LICENSE) © 2026 Dakae. Hermes Agent 명령어 설명의 출처와 저작권 표기는 [NOTICE](NOTICE)를 참고하세요.
