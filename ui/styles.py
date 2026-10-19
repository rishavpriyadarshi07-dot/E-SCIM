"""Custom CSS: dark navy sidebar, white content area, subtle teal accents."""

NAVY = "#0B1F3A"
NAVY_SOFT = "#13315C"
TEAL = "#0E9F9A"
TEAL_SOFT = "#E3F5F4"
INK = "#1B2B40"
MUTED = "#5B6B80"
LINE = "#D9E1EA"

CSS = f"""
<style>
:root {{ --navy:{NAVY}; --teal:{TEAL}; --ink:{INK}; --muted:{MUTED}; --line:{LINE}; }}
.stApp {{ background: #F6F8FB; color: var(--ink); }}
.block-container {{ padding-top: 4.6rem; max-width: 1280px; }}

/* sidebar */
[data-testid="stSidebar"] {{ background: var(--navy); }}
[data-testid="stSidebar"] * {{ color: #E8EEF6; }}
[data-testid="stSidebar"] .stRadio label {{ padding: 5px 8px; border-radius: 6px; }}
[data-testid="stSidebar"] .stRadio label:hover {{ background: {NAVY_SOFT}; }}
[data-testid="stSidebar"] hr {{ border-color: {NAVY_SOFT}; }}
.side-brand {{ font-size: 1.25rem; font-weight: 700; letter-spacing: .5px; margin-bottom: 0; }}
.side-sub {{ font-size: .78rem; color: #9FB3CC !important; margin-bottom: .6rem; }}

/* header banner */
.app-header {{ background: linear-gradient(90deg, var(--navy), {NAVY_SOFT}); color: #fff; padding: 16px 22px;
  border-radius: 10px; border-bottom: 3px solid var(--teal); margin-bottom: 14px; }}
.app-header h1 {{ color:#fff; font-size: 1.45rem; margin: 0; padding: 0; }}
.app-header p {{ color:#C7D5E6; margin: 4px 0 0 0; font-size: .86rem; }}

/* page title */
h2, h3 {{ color: var(--navy); }}
.page-sub {{ color: var(--muted); margin-top: -8px; margin-bottom: 10px; }}

/* metric cards */
[data-testid="stMetric"] {{ background:#fff; border:1px solid var(--line); border-left:4px solid var(--teal);
  border-radius:8px; padding:10px 14px; }}
[data-testid="stMetricLabel"] {{ color: var(--muted); }}
[data-testid="stMetricValue"] {{ color: var(--navy); }}

/* tabs, buttons, forms */
.stTabs [data-baseweb="tab-list"] {{ gap: 4px; border-bottom: 1px solid var(--line); }}
.stTabs [data-baseweb="tab"] {{ color: var(--ink) !important; font-weight: 500; }}
.stTabs [aria-selected="true"] {{ color: var(--teal) !important; }}
.stButton > button[kind="primary"], .stFormSubmitButton > button[kind="primaryFormSubmit"] {{
  background: var(--teal); border-color: var(--teal); color:#fff; }}
.stButton > button[kind="primary"]:hover {{ background: #0B7F7B; border-color:#0B7F7B; }}
[data-testid="stForm"] {{ background:#fff; border:1px solid var(--line); border-radius:10px; }}

/* landing page */
.hero {{ background: radial-gradient(circle at 85% 20%, #14507A 0%, var(--navy) 55%); color:#fff; padding: 38px 40px;
  border-radius: 14px; border-bottom: 4px solid var(--teal); margin-bottom: 16px; }}
.hero h1 {{ color:#fff; font-size: 3rem; margin:0; padding:0; letter-spacing:1px; }}
.hero h2 {{ color:#BFE9E7; font-size: 1.25rem; font-weight:500; margin: 4px 0 10px 0; padding:0; }}
.hero p {{ color:#C7D5E6; max-width: 620px; margin:0; }}
.hero-tag {{ display:inline-block; background:rgba(14,159,154,.25); color:#BFE9E7; border:1px solid var(--teal);
  padding:2px 12px; border-radius:20px; font-size:.78rem; margin-bottom:10px; }}
.section-title {{ color: var(--navy); font-size:1.15rem; font-weight:700; margin: 22px 0 8px 0;
  border-left:4px solid var(--teal); padding-left:10px; }}
.prod-card {{ background:#fff; border:1px solid var(--line); border-radius:10px; padding:14px 16px;
  border-top:4px solid var(--teal); }}
.prod-cat {{ color: var(--muted); font-size:.75rem; text-transform:uppercase; letter-spacing:.5px; }}
.prod-name {{ color: var(--navy); font-weight:600; margin:4px 0; min-height:2.6em; }}
.prod-price {{ color: var(--teal); font-weight:700; }}
.tile-icon {{ font-size:1.8rem; }}
.tile-name {{ color: var(--navy); font-weight:700; margin-top:2px; }}
.tile-desc {{ color: var(--muted); font-size:.85rem; min-height:2.4em; margin-bottom:6px; }}
[data-testid="stVerticalBlockBorderWrapper"] {{ background:#fff; }}

/* SaaS-style landing + dashboard polish */
.st-key-topbar {{ background:#fff; border:1px solid var(--line); border-radius:12px; padding:6px 14px; margin-bottom:14px; }}
.st-key-topbar .stButton > button {{ border:none; background:transparent; color:var(--ink); font-weight:500; box-shadow:none; }}
.st-key-topbar .stButton > button:hover {{ color:var(--teal); background:{TEAL_SOFT}; }}
.st-key-topbar .stButton > button[kind="primary"] {{ background:var(--navy); color:#fff; border-radius:20px; }}
.st-key-topbar [data-testid="stHorizontalBlock"] {{ align-items:center; }}
.tb-brand {{ font-weight:800; font-size:1.15rem; color:var(--navy); display:flex; align-items:center; gap:8px; }}
.tb-logo {{ background:linear-gradient(135deg,var(--teal),{NAVY_SOFT}); color:#fff; width:30px; height:30px; border-radius:8px;
  display:inline-flex; align-items:center; justify-content:center; font-weight:800; }}
.st-key-hero {{ background:linear-gradient(120deg,#FFF6EC 0%,#FDE9EE 55%,#E9F4FB 100%); border:1px solid #F3DDE3;
  border-radius:20px; padding:30px 34px; margin-bottom:18px; }}
.st-key-hero .hero-tag {{ display:inline-block; background:#fff; color:var(--teal); border:1px solid var(--line);
  padding:2px 12px; border-radius:20px; font-size:.78rem; font-weight:600; margin-bottom:12px; }}
.hero-h1 {{ color:var(--navy); font-size:2rem; line-height:1.15; font-weight:800; letter-spacing:.3px; }}
.hero-h1 span {{ color:var(--teal); }}
.hero-p {{ color:var(--muted); margin:12px 0 18px 0; max-width:520px; }}
.hero-link {{ display:block; text-align:center; padding:.45rem .8rem; border:1.5px solid var(--navy); border-radius:8px;
  color:var(--navy) !important; font-weight:600; text-decoration:none !important; white-space:nowrap; background:transparent; }}
.hero-link:hover {{ background:var(--navy); color:#fff !important; }}
.st-key-hero .stButton > button[kind="primary"] {{ background:var(--navy); border-color:var(--navy); }}
.hero-art {{ position:relative; }}
.hero-art svg {{ width:100%; height:auto; }}
.mock {{ position:absolute; right:4px; top:4px; background:#fff; border:1px solid var(--line); border-radius:12px;
  padding:10px 14px; box-shadow:0 8px 24px rgba(11,31,58,.12); min-width:150px; }}
.mock-t {{ font-size:.72rem; color:var(--muted); text-transform:uppercase; letter-spacing:.5px; margin-bottom:4px; }}
.mock-row {{ display:flex; align-items:baseline; gap:8px; }}
.mock-row b {{ color:var(--navy); font-size:1.2rem; }} .mock-row span {{ color:var(--muted); font-size:.8rem; }}
.mock-row.warn b {{ color:#C0392B; }}
.tile-group {{ color:var(--muted); font-size:.8rem; text-transform:uppercase; letter-spacing:.8px; margin:14px 0 6px 2px; }}
[data-testid="stVerticalBlockBorderWrapper"] {{ border-radius:12px; box-shadow:0 1px 3px rgba(11,31,58,.05); }}
.stButton > button {{ border-radius:8px; }}

/* sql code box */
pre {{ border-left: 4px solid var(--teal); }}
.badge {{ display:inline-block; padding:2px 9px; border-radius:10px; font-size:.78rem; font-weight:600; }}
.badge-ok {{ background:{TEAL_SOFT}; color:#0B6F6C; }}
.badge-warn {{ background:#FFF3D6; color:#8A5A00; }}
.badge-bad {{ background:#FDE5E5; color:#9B1C1C; }}
.footer-note {{ color: var(--muted); font-size: .78rem; margin-top: 2rem; }}
</style>
"""
