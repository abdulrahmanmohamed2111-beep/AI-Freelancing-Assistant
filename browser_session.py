"""Opaque browser session cookie. No passwords, model data or URL credentials."""
import re
import streamlit as st
from assistant_core.auth import SESSION_HOURS

COOKIE_NAME='freelance_session_v1'
COOKIE_JS='''export default function(component) {
  const { data, setStateValue } = component;
  const read = () => document.cookie.split('; ').find(v => v.startsWith(data.name + '='));
  const secure = location.protocol === 'https:' ? '; Secure' : '';
  if (data.clear) {
    document.cookie = data.name + '=; Max-Age=0; Path=/; SameSite=Strict' + secure;
    setStateValue('saved', !read());
  } else if (typeof data.token === 'string' && /^[A-Za-z0-9_-]{32,128}$/.test(data.token)) {
    const expected = data.name + '=' + encodeURIComponent(data.token);
    if (read() !== expected) document.cookie = expected + '; Max-Age=' + data.max_age + '; Path=/; SameSite=Strict' + secure;
    setStateValue('saved', read() === expected);
  }
}'''

def read_token():
    token=st.context.cookies.get(COOKIE_NAME)
    return token if isinstance(token,str) and re.fullmatch(r'[A-Za-z0-9_-]{32,128}',token) else None

def sync_cookie(token=None,*,clear=False):
    # JS is a fixed trusted asset. Values go through component data, never HTML
    # or executable string interpolation. Server validation remains authoritative.
    bridge=st.components.v2.component('freelance_session_cookie',js=COOKIE_JS)
    return bridge(data={'name':COOKIE_NAME,'token':token,'clear':clear,'max_age':SESSION_HOURS*3600},
        key='session_cookie_bridge',on_saved_change=lambda:None,height=0)
