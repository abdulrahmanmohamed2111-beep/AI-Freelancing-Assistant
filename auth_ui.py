"""Authentication gate. Passwords never enter application/profile state or logs."""
import streamlit as st
from assistant_core import auth
from browser_session import read_token,sync_cookie


def clear_session(token=None):
    for key in list(st.session_state):
        del st.session_state[key]
    if token:
        st.session_state.auth_token=token


def require_login():
    token=st.session_state.get('auth_token')
    if not token and not st.session_state.get('_clear_auth_cookie'):
        token=read_token()
    try:
        if not auth.accounts_ready():
            st.title('Your freelance workspace')
            st.info('Accounts are not configured yet. Ask the application owner to finish database setup.')
            st.stop()
        principal=auth.session_principal(token) if token else None
    except OSError:
        st.error('Your account service is temporarily unavailable. Please try again shortly.')
        st.stop()
    if principal:
        previous=st.session_state.get('_account_binding')
        if previous != principal.account_id:
            clear_session(token)
            st.session_state['_account_binding']=principal.account_id
        st.session_state.auth_token=token
        persistence=sync_cookie(token)
        if persistence.get('saved') is False:
            st.warning('Your browser blocked the sign-in cookie. Enable cookies for this site to stay signed in after refreshing.')
        return principal
    if token:
        clear_session()
        st.session_state['_clear_auth_cookie']=True
        st.info('Your session has ended. Please sign in again.')
    sync_cookie(clear=bool(st.session_state.get('_clear_auth_cookie')))
    st.title('Your work. Your workspace.')
    st.write('Sign in to manage your profile, assess opportunities and plan delivery.')
    notice=st.session_state.pop('auth_notice',None)
    if notice:
        st.success(notice)
    login,create=st.tabs(['Sign in','Create account'])
    with login,st.form('sign_in',clear_on_submit=True):
        username=st.text_input('Username',key='login_username',max_chars=40)
        password=st.text_input('Password',type='password',key='login_password',max_chars=128)
        submitted=st.form_submit_button('Sign in',type='primary')
    if submitted:
        try:
            token=auth.sign_in(username,password)
            clear_session(token)
            st.rerun()
        except (ValueError,OSError) as exc:
            st.error(str(exc) if isinstance(exc,ValueError) else 'Your account service is temporarily unavailable. Please try again shortly.')
    with create,st.form('create_account',clear_on_submit=True):
        new_name=st.text_input('Choose a username',max_chars=40)
        new_password=st.text_input('Choose a password',type='password',max_chars=128,
                                   help='Use 12–128 characters. Never share your password in chat.')
        confirmation=st.text_input('Confirm password',type='password',max_chars=128)
        registered=st.form_submit_button('Create account',type='primary')
    if registered:
        try:
            if new_password!=confirmation:
                raise ValueError('The passwords do not match.')
            auth.register(new_name,new_password)
            clear_session()
            st.session_state.auth_notice='Account created. Sign in to open your own workspace.'
            st.rerun()
        except (ValueError,OSError) as exc:
            st.error(str(exc) if isinstance(exc,ValueError) else 'Your account service is temporarily unavailable. Please try again shortly.')
    st.caption('Usernames are account identifiers. Email verification and password recovery are not available yet.')
    st.stop()


def logout():
    token=st.session_state.get('auth_token')
    notice=None
    try:
        auth.sign_out(token)
    except OSError:
        notice='Signed out locally. The account service is unavailable; please try signing in again later.'
    finally:
        clear_session()
        st.session_state['_clear_auth_cookie']=True
    if notice:
        st.session_state.auth_notice=notice
    st.rerun()
