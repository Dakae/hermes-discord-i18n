"""Interactive installation for a single Hermes profile and Discord application."""
import argparse
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from discord_api import DiscordAPI
from i18n import ROOT, fields, load, status
from live import run, token

NAME = 'hermes-discord-i18n'


def confirm(question):
    return input(question + ' [y/N] ').strip().lower() in ('y', 'yes', '예', '네')


def choose(packs):
    codes = sorted(set(packs) - {'en'}, key=lambda code: (code != 'ko', code))
    total = len(fields(packs['en'], 'en'))
    if not codes:
        raise ValueError('No translation packs found')
    for i, code in enumerate(codes, 1):
        pack = packs[code]
        print(f"{i}. {pack['language']} ({code}) {len(fields(pack, code))}/{total}")
    choice = input('Language / 언어 (number or code): ').strip()
    if choice in codes:
        return choice
    if choice.isdecimal() and 1 <= int(choice) <= len(codes):
        return codes[int(choice) - 1]
    raise ValueError('Invalid language selection')


def systemctl(*args, check=True):
    return subprocess.run(['systemctl', '--user', *args], check=check,
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)


def automatic_support(home, default, secret):
    if home.resolve() != default.resolve():
        return 'only the default Hermes home supports this timer'
    if not shutil.which('systemctl') or systemctl('show', '--property=Version', check=False).returncode:
        return 'systemd user manager unavailable'
    if not Path('/usr/bin/python3').is_file() or subprocess.run(
            ['/usr/bin/python3', '-I', '-c', 'import sys;sys.exit(sys.version_info < (3,11))']).returncode:
        return 'timer needs /usr/bin/python3 version 3.11+'
    try:
        local = token(home, use_env=False)
    except ValueError:
        local = None
    if local != secret:
        return 'the timer requires the same bot token in ~/.hermes/.env'
    return None


def copy_runtime(base):
    dest = base / '.local/share' / NAME
    units = base / '.config/systemd/user'
    files = [(ROOT / name, dest / name) for name in
             ('i18n.py', 'merge.py', 'discord_api.py', 'live.py')]
    files.extend((p, dest / 'locales' / p.name) for p in (ROOT / 'locales').glob('*.json'))
    files.extend((ROOT / 'systemd' / name, units / name)
                 for name in (NAME + '@.service', NAME + '@.timer'))
    for source, target in files:
        if source.is_symlink() or not source.is_file() or target.is_symlink():
            raise ValueError(f'Unsafe or missing installation file: {target.name}')
        if target.parent == units and target.exists() and source.read_bytes() != target.read_bytes():
            raise ValueError(f'Existing unit differs, review before replacing: {target.name}')
    for source, target in files:
        target.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        with tempfile.NamedTemporaryFile(dir=target.parent, delete=False) as tmp:
            tmp.write(source.read_bytes())
        os.replace(tmp.name, target)


def enable(base, unit):
    copy_runtime(base)
    systemctl('daemon-reload')
    systemctl('enable', '--now', unit)
    systemctl('is-active', '--quiet', unit)
    print('Automatic repair enabled / 자동 복구 활성화:', unit)


def disable(unit):
    systemctl('disable', '--now', unit)
    print('Automatic repair disabled / 자동 복구 중지:', unit)


def wizard(action, home, base):
    if not home.is_dir():
        raise ValueError(f'Hermes home not found: {home}')
    print('Hermes Discord i18n |', home)
    if not (home / 'config.yaml').is_file():
        print('No config.yaml found. Verify the Hermes home and bot before continuing.')
    secret = token(home)
    api = DiscordAPI(secret)
    app = api.application()
    aid = str(app['id'])
    if not aid.isascii() or not aid.isdecimal():
        raise ValueError('Invalid application ID')
    print('Discord bot / 연결된 봇:', app.get('name', ''), aid)
    unit = f'{NAME}@{aid}.timer'
    default = base / '.hermes'
    timer_exists = home.resolve() == default.resolve() and (
        base / '.config/systemd/user' / (NAME + '@.timer')).exists()
    if action == 'disable':
        if not timer_exists:
            print('No default-profile timer installed.')
        elif confirm('Disable automatic repair for this bot? / 자동 복구를 중지할까요?'):
            disable(unit)
        return

    code, packs, auto = None, {}, False
    if action == 'install':
        packs = load(ROOT / 'locales')
        code = choose(packs)
        reason = automatic_support(home, default, secret)
        if reason:
            print('Manual mode / 수동 모드:', reason)
        else:
            print('Safe sync only. Intentional deletions can also be restored.')
            print('Hermes safe 등록 성공 후 모든 설치 언어에서 직접 지운 번역도 복구될 수 있습니다.')
            auto = confirm('Enable automatic repair? / 자동 복구를 활성화할까요?')
            if not auto and timer_exists:
                print('Existing timer unchanged. Use --disable-auto to stop it.')
    elif action == 'sync':
        packs = load(ROOT / 'locales')
    elif not (home / 'discord-i18n' / (aid + '.json')).exists():
        raise ValueError('No installation record for this bot')
    repair = action == 'sync'
    run(api, home, action, code, packs, True, aid, repair_missing=repair)
    print('Global changes affect every server using this bot. 모든 서버에 적용됩니다.')
    if action == 'uninstall':
        print('Remove all managed languages and stop the default-profile timer if installed.')
        print('관리 중인 모든 번역을 제거하고 기본 프로필의 타이머를 중지합니다.')
    elif repair:
        print('Intentional deletions may be restored. 직접 삭제한 번역도 복구될 수 있습니다.')
    if not confirm('Proceed? / 진행할까요?'):
        print('Cancelled / 취소됨')
        return
    if action == 'uninstall' and timer_exists:
        disable(unit)
    _, _, warnings = run(api, home, action, code, packs, False, aid, repair_missing=repair)
    if code:
        counts = status(api.commands(aid), packs['en'], packs[code])
        print(f"Discord matching / 일치 {counts['matching']}/{counts['eligible']}")
    if auto:
        enable(base, unit)
    if warnings:
        print('Finished with review warnings (exit 1). 적용 후 검토할 경고가 있습니다.')
        return 1
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--hermes-home', type=Path,
                        default=Path(os.getenv('HERMES_HOME') or Path.home()/'.hermes'))
    group = parser.add_mutually_exclusive_group()
    for flag, action in [('--uninstall', 'uninstall'), ('--repair', 'sync'), ('--disable-auto', 'disable')]:
        group.add_argument(flag, dest='action', action='store_const', const=action)
    args = parser.parse_args()
    try:
        if sys.version_info < (3, 11) or sys.platform != 'linux':
            raise ValueError('Requires Linux and Python 3.11+')
        os.umask(0o077)
        return wizard(args.action or 'install', args.hermes_home.expanduser(), Path.home())
    except (KeyboardInterrupt, EOFError):
        print('Interrupted. Check live status before retrying.', file=sys.stderr)
        return 130
    except (OSError, RuntimeError, ValueError, KeyError, TypeError, subprocess.CalledProcessError) as exc:
        print(f'Error: {exc}', file=sys.stderr)
        return 2


if __name__ == '__main__':
    sys.exit(main())
