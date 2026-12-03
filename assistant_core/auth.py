"""Local accounts with scrypt passwords, revocable sessions and login throttling."""
from datetime import datetime, timedelta, timezone
from hashlib import scrypt, sha256
from hmac import compare_digest
import re
import secrets
from uuid import uuid4

from psycopg.types.json import Jsonb
from assistant_core import database
from assistant_core.access import Principal

LOGIN_ERROR = 'Could not sign in. Check your credentials or try again later.'
SESSION_HOURS = 12


def normalized_username(value):
    value = value.strip().lower()
    if not re.fullmatch(r'[a-z0-9][a-z0-9_.-]{2,39}',value):
        raise ValueError('Use 3–40 letters, numbers, dots, underscores or hyphens for your username.')
    return value


def hash_password(password):
    if not isinstance(password,str) or not 12 <= len(password) <= 128:
        raise ValueError('Use a password between 12 and 128 characters.')
    salt=secrets.token_bytes(16)
    digest=scrypt(password.encode(),salt=salt,n=2**17,r=8,p=1,maxmem=256*1024*1024,dklen=32)
    return 'scrypt$131072$8$1$'+salt.hex()+'$'+digest.hex()


def verify_password(password, encoded):
    try:
        algorithm,n,r,p,salt,digest=encoded.split('$')
        if (algorithm,n,r,p)!=('scrypt','131072','8','1') or len(password)>128:
            return False
        candidate=scrypt(password.encode(),salt=bytes.fromhex(salt),n=2**17,r=8,p=1,
                         maxmem=256*1024*1024,dklen=32)
        return compare_digest(candidate,bytes.fromhex(digest))
    except (ValueError,TypeError,AttributeError):
        return False


def accounts_ready():
    if not database.database_url():
        return False
    with database.connection() as db:
        return db.execute("SELECT to_regclass('accounts') IS NOT NULL").fetchone()[0]


def register(username,password):
    username=normalized_username(username)
    encoded=hash_password(password)
    account_id=uuid4().hex
    workspace='user:'+account_id
    from assistant_core.profile import Profile
    payload=Profile(display_name=username).model_dump()
    with database.connection() as db:
        # Serialize same-name registrations without leaking SQL/credentials.
        db.execute('SELECT pg_advisory_xact_lock(hashtextextended(%s,0))',('account:'+username,))
        if db.execute('SELECT 1 FROM accounts WHERE username=%s',(username,)).fetchone():
            raise ValueError('That username is unavailable. Choose another one.')
        db.execute('INSERT INTO workspaces(id,synthetic) VALUES (%s,false)',(workspace,))
        db.execute('INSERT INTO accounts(id,username,password_hash,workspace_id) VALUES (%s,%s,%s,%s)',
                   (account_id,username,encoded,workspace))
        db.execute('INSERT INTO profiles(workspace_id,payload,revision) VALUES (%s,%s,1)',(workspace,Jsonb(payload)))
        db.execute('INSERT INTO profile_versions(workspace_id,revision,payload) VALUES (%s,1,%s)',(workspace,Jsonb(payload)))
    return Principal(account_id,username,workspace)


def sign_in(username,password):
    try:
        username=normalized_username(username)
    except (ValueError,AttributeError):
        raise ValueError(LOGIN_ERROR) from None
    key=sha256(username.encode()).hexdigest()
    now=datetime.now(timezone.utc)
    denied=False
    token=None
    with database.connection() as db:
        db.execute('INSERT INTO login_attempts(account_key) VALUES (%s) ON CONFLICT DO NOTHING',(key,))
        attempts=db.execute('SELECT failures,blocked_until,updated_at FROM login_attempts WHERE account_key=%s FOR UPDATE',(key,)).fetchone()
        if attempts[1] and attempts[1]>now:
            denied=True
        else:
            row=db.execute('SELECT id,password_hash,disabled FROM accounts WHERE username=%s',(username,)).fetchone()
            # Same expensive hash on unknown accounts to reduce username timing leaks.
            encoded=row[1] if row else 'scrypt$131072$8$1$'+'00'*16+'$'+'00'*32
            valid=verify_password(password,encoded)
            if not row or row[2] or not valid:
                failures=attempts[0]+1 if now-attempts[2]<timedelta(minutes=15) else 1
                blocked=now+timedelta(minutes=15) if failures>=5 else None
                db.execute('UPDATE login_attempts SET failures=%s,blocked_until=%s,updated_at=%s WHERE account_key=%s',
                           (failures,blocked,now,key))
                denied=True
            else:
                token=secrets.token_urlsafe(32)
                db.execute('DELETE FROM login_attempts WHERE account_key=%s',(key,))
                db.execute('DELETE FROM account_sessions WHERE expires_at<=%s',(now,))
                db.execute('INSERT INTO account_sessions(token_hash,account_id,expires_at) VALUES (%s,%s,%s)',
                           (sha256(token.encode()).hexdigest(),row[0],now+timedelta(hours=SESSION_HOURS)))
    # Raise after the transaction commits so failed attempts actually persist.
    if denied:
        raise ValueError(LOGIN_ERROR)
    return token


def session_principal(token):
    if not isinstance(token,str) or len(token)>128:
        return None
    with database.connection() as db:
        row=db.execute('''SELECT a.id,a.username,a.workspace_id FROM account_sessions s
            JOIN accounts a ON a.id=s.account_id
            WHERE s.token_hash=%s AND s.expires_at>now() AND NOT a.disabled''',
            (sha256(token.encode()).hexdigest(),)).fetchone()
    return Principal(*row) if row else None


def sign_out(token):
    if isinstance(token,str):
        with database.connection() as db:
            db.execute('DELETE FROM account_sessions WHERE token_hash=%s',(sha256(token.encode()).hexdigest(),))
