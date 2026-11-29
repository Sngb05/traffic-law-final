"""build/ 의 평문 데이터·이미지를 암호화해서 docs/ 에 넣는다 (GitHub에는 docs/ 만 올라감).

방식: PBKDF2-SHA256(비밀번호, salt, 310000회) -> 64바이트 = AES-256-CBC 키 32 + HMAC-SHA256 키 32
파일 형식: IV(16) | 암호문 | HMAC(IV|암호문)(32)   — 브라우저 WebCrypto로 검증 후 복호화
비밀번호: 프로젝트 폴더의 .site-password.txt (없으면 새로 만든다, git에는 안 올라감)
사용법: python3 tools/encrypt.py
"""
import base64, hashlib, hmac, json, os, secrets, shutil, subprocess, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BUILD = os.path.join(ROOT, 'build')
DOCS = os.path.join(ROOT, 'docs')
PW_FILE = os.path.join(ROOT, '.site-password.txt')
ITER = 310000

WORDS = ('apple bike cloud dawn east field green harbor island jungle kite lemon maple night ocean pine quiet river '
         'stone tiger urban valley water yellow zebra amber brick cedar delta ember frost globe honey ivory jade '
         'koala lotus metro north olive pearl quartz robin solar tulip ultra violet willow young zinc bamboo canyon '
         'denim eagle falcon garnet hazel indigo juniper kernel lunar marble nectar orbit pepper radar silver timber').split()


def password():
    if os.path.exists(PW_FILE):
        pw = open(PW_FILE, encoding='utf-8').read().strip().splitlines()[0].strip()
        if pw:
            return pw
    pw = '-'.join(secrets.choice(WORDS) for _ in range(4)) + '-' + str(secrets.randbelow(90) + 10)
    with open(PW_FILE, 'w', encoding='utf-8') as f:
        f.write(pw + '\n\n# 교통규범 기말노트 사이트 비밀번호 (이 파일은 깃허브에 올라가지 않음)\n')
    os.chmod(PW_FILE, 0o600)
    return pw


def encrypt_bytes(data, enc_key, mac_key):
    iv = secrets.token_bytes(16)
    ct = subprocess.run(['openssl', 'enc', '-aes-256-cbc', '-K', enc_key.hex(), '-iv', iv.hex(), '-nosalt'],
                        input=data, capture_output=True, check=True).stdout
    tag = hmac.new(mac_key, iv + ct, hashlib.sha256).digest()
    return iv + ct + tag


def main():
    pw = password()
    lock_path = os.path.join(DOCS, 'data', 'lock.json')
    # salt 는 유지(비밀번호가 같으면 기기에 저장된 키가 계속 유효)
    salt = None
    if os.path.exists(lock_path):
        try:
            old = json.load(open(lock_path))
            salt = base64.b64decode(old['salt'])
        except Exception:
            salt = None
    salt = salt or secrets.token_bytes(16)
    key = hashlib.pbkdf2_hmac('sha256', pw.encode('utf-8'), salt, ITER, dklen=64)
    enc_key, mac_key = key[:32], key[32:]
    check = hmac.new(mac_key, b'tl-final-check', hashlib.sha256).digest()

    for sub in ('data', 'img'):
        os.makedirs(os.path.join(DOCS, sub), exist_ok=True)  # 같은 이름은 덮어쓴다
    n = 0
    for name in sorted(os.listdir(os.path.join(BUILD, 'data'))):
        if name.endswith('.json'):
            raw = open(os.path.join(BUILD, 'data', name), 'rb').read()
            open(os.path.join(DOCS, 'data', name[:-5] + '.bin'), 'wb').write(encrypt_bytes(raw, enc_key, mac_key))
            n += 1
    for name in sorted(os.listdir(os.path.join(BUILD, 'img'))):
        if name.endswith('.jpg'):
            raw = open(os.path.join(BUILD, 'img', name), 'rb').read()
            open(os.path.join(DOCS, 'img', name[:-4] + '.bin'), 'wb').write(encrypt_bytes(raw, enc_key, mac_key))
            n += 1
    json.dump(dict(v=1, salt=base64.b64encode(salt).decode(), iter=ITER,
                   check=base64.b64encode(check).decode()), open(lock_path, 'w'))
    print(f'encrypted {n} files -> docs/  (password file: .site-password.txt)')


if __name__ == '__main__':
    main()
