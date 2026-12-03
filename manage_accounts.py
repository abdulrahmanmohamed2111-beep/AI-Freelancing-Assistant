"""Local administrator action; never expose this command through the web UI."""
import argparse
from assistant_core import database
from assistant_core.auth import normalized_username


def claim_legacy_profile(username):
    username=normalized_username(username)
    with database.connection() as db:
        db.execute("SELECT id FROM workspaces WHERE id='personal' FOR UPDATE")
        account=db.execute('SELECT id,workspace_id FROM accounts WHERE username=%s FOR UPDATE',(username,)).fetchone()
        if not account:
            raise ValueError('Create this account through the application first.')
        owner=db.execute("SELECT id FROM accounts WHERE workspace_id='personal'").fetchone()
        if owner:
            if owner[0]==account[0]:
                return False
            raise ValueError('The legacy profile already belongs to another account. No ownership was changed.')
        existing=db.execute('SELECT payload FROM profiles WHERE workspace_id=%s',(account[1],)).fetchone()
        if existing:
            content=dict(existing[0]); content.pop('display_name',None)
            if any(bool(value) for value in content.values()):
                raise ValueError('This account has profile content. Use an empty account so both profiles remain available.')
        if db.execute('SELECT 1 FROM jobs WHERE workspace_id=%s LIMIT 1',(account[1],)).fetchone():
            raise ValueError('This account already has opportunities. Use an empty account.')
        db.execute("UPDATE accounts SET workspace_id='personal' WHERE id=%s",(account[0],))
        db.execute('DELETE FROM account_sessions WHERE account_id=%s',(account[0],))
        # Legacy documents, embeddings, runs and estimates keep their IDs and FKs.
        # The unused initial blank workspace is retained; nothing is deleted.
    return True


if __name__=='__main__':
    parser=argparse.ArgumentParser(description='Assign the existing personal workspace to its owner. Run only on the trusted application host.')
    parser.add_argument('--claim-legacy',required=True,metavar='USERNAME')
    args=parser.parse_args()
    try:
        changed=claim_legacy_profile(args.claim_legacy)
        print('Legacy workspace linked. Sign in again to view your existing profile and saved work.' if changed else 'This account already owns the legacy workspace.')
    except (ValueError,OSError) as exc:
        parser.exit(1,str(exc)+'\n')
