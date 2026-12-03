"""Presentation only: styles and escaped display components."""
from html import escape

import streamlit as st


def styles():
    st.markdown('''<style>
    .stApp {background:#f5f7fa;color:#172b43}
    .block-container {max-width:1220px;padding-top:2.5rem;padding-bottom:3rem}
    h1,h2,h3 {letter-spacing:-.035em;color:#172b43}
    h1 {font-size:2.65rem!important;line-height:1.15!important;font-weight:750!important}
    h3 {font-size:1.18rem!important}
    [data-testid="stHeader"] {background:rgba(245,247,250,.95)}
    [data-testid="stSidebar"] {background:#fff;border-right:1px solid #e2e8f0}
    [data-testid="stSidebar"] .block-container {padding-top:2rem}
    [data-testid="stSidebar"] hr {margin:1.4rem 0}
    [data-testid="stVerticalBlockBorderWrapper"] > div {border-radius:16px}
    [data-testid="stTextArea"] textarea {background:#f8fafc;color:#172b43!important;
      border-radius:10px;line-height:1.75;font-size:15px}
    [data-testid="stTextArea"] textarea:disabled {-webkit-text-fill-color:#44566c;opacity:1}
    [data-testid="stButton"] button,[data-testid="stDownloadButton"] button {
      border-radius:10px;min-height:45px;font-weight:600;transition:background .15s}
    [data-testid="stBaseButton-primary"] {background:#087f73;border:1px solid #087f73;color:white}
    [data-testid="stBaseButton-primary"]:hover {background:#06665d;border-color:#06665d;color:white}
    button:focus-visible,textarea:focus-visible {outline:3px solid #30b4a2!important;outline-offset:3px}
    [data-testid="stMetric"] {background:#fff;border:1px solid #e1e8ef;border-radius:14px;padding:18px 20px}
    [data-testid="stMetricValue"] {font-size:1.65rem;font-weight:700}
    [data-baseweb="tab-list"] {gap:22px;border-bottom:1px solid #dfe6ed}
    [data-baseweb="tab"] {padding:12px 0;font-weight:600}
    .brand {display:flex;gap:10px;align-items:center;font-weight:750;font-size:21px;margin:8px 0 30px}
    .brand-icon {background:#087f73;color:white;width:37px;height:37px;display:grid;place-items:center;border-radius:11px;font-size:22px}
    .eyebrow {font-size:11px;font-weight:750;letter-spacing:.14em;color:#66788c;margin:18px 0 12px;text-transform:uppercase}
    .nav-active {background:#e8f5f2;color:#086b60;border-radius:9px;padding:12px 14px;font-size:14px;font-weight:650}
    .roadmap {padding:10px 14px;color:#65768b;font-size:13px;display:flex;justify-content:space-between;gap:10px}
    .roadmap small {color:#65768b;font-size:10px;border:1px solid #e0e6ec;border-radius:5px;padding:1px 5px}
    .workspace {border-top:1px solid #e4eaf0;margin-top:34px;padding-top:20px;font-size:13px;color:#61748a}
    .workspace strong {color:#223b51;display:block;margin-bottom:4px}
    .topline {display:flex;align-items:center;justify-content:space-between;gap:12px;margin:10px 0 28px;color:#64768a;font-size:12px}
    .pill {display:inline-block;background:#e6f3f0;border:1px solid #c9e6df;color:#08685e;border-radius:30px;padding:5px 11px;font-size:11px;font-weight:650}
    .intro {max-width:650px;color:#607187;font-size:16px;line-height:1.7;margin:0 0 22px}
    .steps {display:flex;gap:10px;align-items:center;color:#6c7c8f;font-size:12px;margin:4px 0 28px;flex-wrap:wrap}
    .steps strong {color:#087f73}.steps span {color:#b3bdc8}
    .demo-note {border-left:3px solid #d5a54a;background:#fff8e9;padding:12px 15px;border-radius:7px;color:#775b21;font-size:13px;line-height:1.6;margin-bottom:20px}
    .guide {background:#eaf2f5;border:1px solid #dae6ec;border-radius:16px;padding:25px;margin-top:0}
    .guide h3 {margin:0 0 10px;font-size:19px!important}.guide p {font-size:13px;color:#52697c;line-height:1.7}
    .guide-item {display:flex;gap:12px;margin-top:22px;font-size:13px;line-height:1.6}
    .guide-num {flex-shrink:0;width:26px;height:26px;border:1px solid #cbdde3;border-radius:8px;text-align:center;color:#087267;font-weight:700}
    .guide-item strong {display:block;color:#233d51}.guide-item div {color:#587083}
    .empty {padding:36px 24px;text-align:center;border:1px dashed #cbd7e2;border-radius:16px;background:#f9fbfc;margin-top:16px}
    .empty-icon {margin:auto auto 12px;border-radius:12px;background:#e8f2f1;width:44px;height:44px;display:grid;place-items:center;color:#087f73;font-size:24px}
    .empty strong {font-size:16px}.empty p {color:#6a7e91;font-size:13px;margin:8px 0 0}
    .evidence {border:1px solid #e0e7ee;background:white;border-radius:12px;padding:18px 20px;margin:12px 0}
    .evidence-title {font-weight:650;color:#20374d;line-height:1.6;font-size:15px;overflow-wrap:anywhere}
    .source {border-left:2px solid #b7dcd4;padding-left:12px;margin-top:12px;color:#5a7182;font-size:13px;line-height:1.6;overflow-wrap:anywhere}
    .source small {display:block;color:#527067;font-size:10px;letter-spacing:.08em;margin-bottom:4px}
    .footer {color:#6b7c8f;font-size:11px;margin-top:30px;padding-top:17px;border-top:1px solid #dfe6ed}
    .file-tree {background:#fff;border:1px solid #dce6ed;border-radius:14px;padding:18px 20px;margin:12px 0;font-size:15px;overflow-wrap:anywhere}
    .file-tree-header {display:flex;justify-content:space-between;gap:12px;border-bottom:1px solid #e7edf2;padding-bottom:12px;margin-bottom:10px}
    .file-tree-header strong {color:#20374d}.file-tree-header span {color:#66788c;font-size:13px}
    .file-tree ul {list-style:none;margin:0;padding-left:22px;border-left:1px solid #dce6ed}
    .file-tree > ul {padding-left:0;border-left:0}
    .file-tree li {list-style:none;margin:0;padding:5px 0}
    .file-tree summary {cursor:pointer;color:#23586a;padding:3px 0;font-weight:600}
    .file-tree summary:focus-visible {outline:2px solid #30b4a2;outline-offset:3px}
    .file-tree .file-row {display:flex;align-items:baseline;gap:10px;line-height:1.65}
    .file-tree .file-icon {color:#087f73;font-family:monospace;flex-shrink:0;min-width:20px;font-size:14px}
    .file-tree .file-name {font-family:ui-monospace,Consolas,monospace;color:#20374d;font-size:14px}
    .file-tree .file-purpose {font-family:inherit;font-size:13px;color:#6a7e91;margin-left:8px}
    @media(max-width:600px){.file-tree .file-row{flex-wrap:wrap;gap:4px}.file-tree .file-purpose{width:100%;margin-left:30px}}
    @media(max-width:700px){.block-container{padding:1.5rem 1rem}h1{font-size:2rem!important}.topline{margin-bottom:20px}.guide{padding:20px}.steps{gap:7px}}
    </style>''', unsafe_allow_html=True)


def evidence_card(description, quote):
    st.markdown(f'<div class="evidence"><div class="evidence-title">{escape(description)}</div>'
                f'<div class="source"><small>SOURCE EVIDENCE</small>“{escape(quote)}”</div></div>',
                unsafe_allow_html=True)


def delivery_structure_html(paths):
    """Render suggested paths only; never inspect or create filesystem entries."""
    tree = {}
    unique = set()
    folders = set()
    for path in paths:
        normalized = path.strip().replace("\\", "/")
        parts = normalized.split("/")
        if not normalized or len(parts)>12 or any(p in {"", ".", ".."} for p in parts) or ":" in parts[0]:
            continue
        if normalized in unique:
            continue
        unique.add(normalized)
        node = tree
        for index, part in enumerate(parts[:-1]):
            folders.add("/".join(parts[:index+1]))
            node = node.setdefault(part, {"children":{}, "file":False})["children"]
        node.setdefault(parts[-1], {"children":{}, "file":False})["file"] = True

    def render(node):
        rows=[]
        for name, value in sorted(node.items(),key=lambda pair:(not bool(pair[1]['children']),pair[0].lower())):
            label=escape(name)
            if value['children']:
                rows.append('<li><details open><summary><span aria-hidden="true">📁 </span>'+label+'/</summary><ul>'+render(value['children'])+'</ul></details></li>')
            if value['file']:
                icon="‹/›" if name.rsplit('.',1)[-1].lower() in {'py','js','ts','tsx','jsx','sql','html','css','sh','r'} else "▤"
                purpose={'main.py':'Application entry point','database.py':'Database access',
                         'schemas.py':'Data validation schemas','models.py':'Data models',
                         'requirements.txt':'Python dependencies','pyproject.toml':'Python project configuration',
                         'package.json':'JavaScript project configuration','readme.md':'Project documentation'}.get(name.lower(),'')
                if name.lower().startswith('test_') and name.endswith('.py'):
                    purpose='Automated tests'
                hint='<span class="file-purpose" title="Typical role inferred from the file name">'+purpose+'</span>' if purpose else ''
                rows.append('<li><div class="file-row"><span class="file-icon" aria-hidden="true">'+icon+'</span><span class="file-name">'+label+'</span>'+hint+'</div></li>')
        return ''.join(rows)

    counts=f"{len(unique)} {'file' if len(unique)==1 else 'files'} · {len(folders)} {'folder' if len(folders)==1 else 'folders'}"
    return ('<div class="file-tree" aria-label="Suggested project files"><div class="file-tree-header">'
            '<strong>Project files</strong><span>'+counts+'</span></div><ul>'
            +render(tree)+'</ul></div>')


def delivery_structure(paths):
    st.markdown(delivery_structure_html(paths),unsafe_allow_html=True)
