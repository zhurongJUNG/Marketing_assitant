# -*- coding: utf-8 -*-
"""
后台数据层：SQLite 持久化
表：users(三角色)、products(含detail)、profiles(绑定销售)、chat_logs(绑定销售)、
    analysis_rules(分析要点规则)、settings(LLM配置)
首次启动自动播种；生产可替换为 MySQL/PG，接口层不变。
"""
import json
import sqlite3
import threading
import uuid
from datetime import datetime
from pathlib import Path

DB_PATH = Path(__file__).resolve().parent / "marketing.db"
_lock = threading.Lock()

def _conn():
    c = sqlite3.connect(DB_PATH, check_same_thread=False)
    c.row_factory = sqlite3.Row
    c.execute("PRAGMA journal_mode=WAL")
    return c

def _migrate(c):
    """轻量迁移：老库补列（avatars/avatar_tasks 为增量表，CREATE IF NOT EXISTS 覆盖）。"""
    cols = {r[1] for r in c.execute("PRAGMA table_info(products)")}
    if cols and "detail" not in cols:
        c.execute("ALTER TABLE products ADD COLUMN detail TEXT")
    for table, col, ddl in [
        ("chat_logs", "sales_id", "TEXT"),
        ("chat_logs", "customer_type", "TEXT"),
        ("profiles", "sales_id", "TEXT"),
        ("products", "detail", "TEXT"),
    ]:
        tcols = {r[1] for r in c.execute(f"PRAGMA table_info({table})")}
        if tcols and col not in tcols:
            c.execute(f"ALTER TABLE {table} ADD COLUMN {col} {ddl}")

def init_db(seed_products):
    """建表并播种（仅当对应表为空时）。seed_products: {industry: [prod_dict]}"""
    with _lock, _conn() as c:
        _migrate(c)
        c.executescript("""
        CREATE TABLE IF NOT EXISTS users(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE, password TEXT, role TEXT,      -- admin / sales / consumer
            display_name TEXT, phone TEXT,
            created_at TEXT
        );
        CREATE TABLE IF NOT EXISTS products(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            product_id TEXT UNIQUE, industry TEXT, name TEXT,
            price REAL, attrs TEXT,
            features TEXT, desc TEXT, hit_rate REAL DEFAULT 0.5,
            detail TEXT,                     -- 详情 JSON：亮点/保障责任/适用人群/常见问题/图文段落
            status TEXT DEFAULT 'active',
            created_at TEXT, updated_at TEXT
        );
        CREATE TABLE IF NOT EXISTS profiles(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            customer_id TEXT UNIQUE, name TEXT, phone TEXT,
            industry TEXT, tags TEXT, intent_level TEXT, note TEXT,
            sales_id TEXT, customer_type TEXT DEFAULT '普通客户',
            created_at TEXT, updated_at TEXT
        );
        CREATE TABLE IF NOT EXISTS chat_logs(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id TEXT, industry TEXT,
            role TEXT, text TEXT, slots TEXT, recommendations TEXT,
            customer_id TEXT, sales_id TEXT, customer_type TEXT,
            source TEXT DEFAULT 'text',
            created_at TEXT
        );
        CREATE TABLE IF NOT EXISTS analysis_rules(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            scene TEXT,                      -- dialog / script / qc
            title TEXT, content TEXT,        -- 分析要点规则内容
            enabled INTEGER DEFAULT 1,
            updated_at TEXT
        );
        CREATE TABLE IF NOT EXISTS settings(
            key TEXT PRIMARY KEY, value TEXT, updated_at TEXT
        );
        CREATE TABLE IF NOT EXISTS avatars(             -- 销售数字分身（Duix-Avatar）
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            avatar_id TEXT UNIQUE, sales_id TEXT, name TEXT,
            video_url TEXT,             -- 形象视频（10秒左右真人出镜）
            audio_url TEXT,             -- 声音克隆参考音频
            voice_ref TEXT,             -- TTS reference JSON（训练产物）
            status TEXT DEFAULT 'active',
            created_at TEXT, updated_at TEXT
        );
        CREATE TABLE IF NOT EXISTS avatar_tasks(        -- 分身视频合成任务
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            task_id TEXT UNIQUE, avatar_id TEXT, sales_id TEXT,
            text TEXT, video_path TEXT,
            state TEXT DEFAULT 'pending',   -- pending/running/success/failed/fallback
            progress INTEGER DEFAULT 0, error TEXT,
            created_at TEXT, updated_at TEXT
        );
        CREATE INDEX IF NOT EXISTS idx_logs_session ON chat_logs(session_id);
        CREATE INDEX IF NOT EXISTS idx_logs_ind ON chat_logs(industry);
        CREATE INDEX IF NOT EXISTS idx_logs_sales ON chat_logs(sales_id);
        CREATE INDEX IF NOT EXISTS idx_avt_sales ON avatars(sales_id);
        CREATE INDEX IF NOT EXISTS idx_task_avatar ON avatar_tasks(avatar_id);
        """)
        now = f"{datetime.now():%Y-%m-%d %H:%M:%S}"
        # 用户播种
        if c.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 0:
            users = [
                ("admin", "admin123", "admin", "系统管理员", ""),
                ("sales1", "sales123", "sales", "销售-王敏", "138****1001"),
                ("sales2", "sales123", "sales", "销售-李强", "138****1002"),
                ("consumer1", "cons123", "consumer", "顾客-赵女士", "138****2001"),
            ]
            for u, p, r, n, ph in users:
                c.execute("INSERT INTO users(username,password,role,display_name,phone,created_at)"
                          " VALUES(?,?,?,?,?,?)", (u, p, r, n, ph, now))
        # 产品播种
        if c.execute("SELECT COUNT(*) FROM products").fetchone()[0] == 0:
            for industry, prods in seed_products.items():
                for p in prods:
                    price = p.get("premium") or p.get("fee") or p.get("price")
                    attrs = {k: v for k, v in p.items() if k not in
                             ("productId", "name", "premium", "fee", "price", "features",
                              "desc", "hitRate")}
                    detail = p.get("_detail") or {
                        "highlights": p.get("features", []),
                        "responsibilities": [], "suitable": "", "faq": [],
                        "sections": [],
                    }
                    c.execute("INSERT INTO products(product_id, industry, name, price, attrs,"
                              " features, desc, hit_rate, detail, status, created_at, updated_at)"
                              " VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
                              (p["productId"], industry, p["name"], price,
                               json.dumps(attrs, ensure_ascii=False),
                               json.dumps(p.get("features", []), ensure_ascii=False),
                               p.get("desc", ""), p.get("hitRate", 0.5),
                               json.dumps(detail, ensure_ascii=False), "active", now, now))
        # 画像播种（绑定销售）
        if c.execute("SELECT COUNT(*) FROM profiles").fetchone()[0] == 0:
            samples = [
                ("C0001", "王女士", "138****0001", "insurance", ["有孩家庭", "教育规划", "预算明确"], "B", "孩子5岁，关注重疾+教育金", "sales1", "重疾潜在客户"),
                ("C0002", "李先生", "139****0002", "insurance", ["家庭支柱", "有房贷"], "A", "35岁，关注定寿与重疾", "sales1", "高意向客户"),
                ("C0003", "张阿姨", "136****0003", "mall", ["孝心消费", "健康关注"], "B", "常为老伴选购健康类商品", "sales2", "商城会员"),
                ("C0004", "陈先生", "135****0004", "telecom", ["家宽需求", "流量敏感"], "C", "月底到期，比价中", "sales2", "普通客户"),
            ]
            for cid, name, phone, ind, tags, lv, note, sid, ctype in samples:
                c.execute("INSERT INTO profiles(customer_id,name,phone,industry,tags,intent_level,note,"
                          "sales_id,customer_type,created_at,updated_at) VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                          (cid, name, phone, ind, json.dumps(tags, ensure_ascii=False), lv, note, sid, ctype, now, now))
        # 分析要点规则播种
        if c.execute("SELECT COUNT(*) FROM analysis_rules").fetchone()[0] == 0:
            rules = [
                ("dialog", "接待分析要点", "1.识别客户核心诉求与购买阶段（了解/比较/决策）；2.提取关注点与抗性点并区分主次；3.判断意向等级（A高/B中/C低）需给出依据；4.输出画像标签；5.行动建议须具体可执行、带时间要求；6.发现合规风险表述须单独提示。"),
                ("script", "话术生成要点", "1.话术须自然口语化、以提问推进对话；2.产品字段（价格/保额/流量等）必须与产品数据一致；3.针对客户画像标签个性化；4.先回应客户抗性再推进卖点；5.结尾给出明确下一步动作；6.禁止绝对化承诺与违规表述。"),
                ("qc", "质检分析要点", "1.对照合规红线：绝对化承诺、夸大收益、保本保息类表述；2.检查流程规范：身份核验、费用告知、免责告知；3.检查服务态度用语；4.命中须给出原文片段与整改建议；5.区分轻微提示与严重违规。"),
            ]
            for scene, title, content in rules:
                c.execute("INSERT INTO analysis_rules(scene,title,content,enabled,updated_at)"
                          " VALUES(?,?,?,1,?)", (scene, title, content, now))
        # 设置播种（upsert：老库补 Duix 服务地址缺行）
        for k, v in [("llm_base_url", ""), ("llm_api_key", ""), ("llm_model", ""),
                     ("duix_video_api", "http://127.0.0.1:8383"),    # Duix.Avatar 视频合成
                     ("duix_tts_api", "http://127.0.0.1:18180")]:     # Duix.Avatar TTS/声音克隆
            c.execute("INSERT INTO settings(key,value,updated_at) VALUES(?,?,?)"
                      " ON CONFLICT(key) DO NOTHING", (k, v, now))

# ================================================================ 用户
def _row_to_user(r):
    return {"id": r["id"], "username": r["username"], "role": r["role"],
            "displayName": r["display_name"], "phone": r["phone"] or ""}

def get_user(username):
    with _lock, _conn() as c:
        r = c.execute("SELECT * FROM users WHERE username=?", (username,)).fetchone()
        if not r:
            return None, None
        return _row_to_user(r), r["password"]

def list_users(role=None):
    with _lock, _conn() as c:
        q = "SELECT * FROM users" + (" WHERE role=?" if role else "") + " ORDER BY id"
        return [_row_to_user(r) for r in c.execute(q, (role,) if role else ())]

def upsert_user(data):
    now = f"{datetime.now():%Y-%m-%d %H:%M:%S}"
    with _lock, _conn() as c:
        if data.get("username") and c.execute("SELECT 1 FROM users WHERE username=?", (data["username"],)).fetchone():
            c.execute("UPDATE users SET role=?, display_name=?, phone=? WHERE username=?",
                      (data["role"], data.get("displayName", ""), data.get("phone", ""), data["username"]))
            if data.get("password"):
                c.execute("UPDATE users SET password=? WHERE username=?", (data["password"], data["username"]))
            return data["username"], "updated"
        if not data.get("username") or not data.get("password"):
            raise ValueError("username/password 必填")
        c.execute("INSERT INTO users(username,password,role,display_name,phone,created_at)"
                  " VALUES(?,?,?,?,?,?)",
                  (data["username"], data["password"], data["role"],
                   data.get("displayName", ""), data.get("phone", ""), now))
        return data["username"], "created"

def delete_user(username):
    with _lock, _conn() as c:
        if username == "admin":
            return False
        return c.execute("DELETE FROM users WHERE username=?", (username,)).rowcount > 0

# ================================================================ 会话令牌（内存态，重启失效）
_tokens = {}

def issue_token(username, role):
    token = uuid.uuid4().hex
    _tokens[token] = {"username": username, "role": role}
    return token

def resolve_token(token):
    return _tokens.get(token or "")

# ================================================================ 产品
def _row_to_product(r):
    out = {"productId": r["product_id"], "industry": r["industry"], "name": r["name"],
           "price": r["price"], "features": json.loads(r["features"] or "[]"),
           "desc": r["desc"], "hitRate": r["hit_rate"], "status": r["status"],
           "createdAt": r["created_at"], "updatedAt": r["updated_at"], **json.loads(r["attrs"] or "{}")}
    if "detail" in r.keys():
        out["detail"] = json.loads(r["detail"]) if r["detail"] else None
    return out

def list_products(industry=None, include_off=False):
    with _lock, _conn() as c:
        q, args = "SELECT * FROM products", []
        if industry:
            q += " WHERE industry=?"; args.append(industry)
            if not include_off:
                q += " AND status='active'"
        elif not include_off:
            q += " WHERE status='active'"
        q += " ORDER BY industry, id"
        return [_row_to_product(r) for r in c.execute(q, args)]

def get_product(industry, product_id):
    with _lock, _conn() as c:
        r = c.execute("SELECT * FROM products WHERE industry=? AND product_id=?",
                      (industry, product_id)).fetchone()
        return _row_to_product(r) if r else None

def upsert_product(data):
    now = f"{datetime.now():%Y-%m-%d %H:%M:%S}"
    industry = data["industry"]
    reserved = ("productId", "industry", "name", "price", "features", "desc", "hitRate", "status",
                "createdAt", "updatedAt", "detail")
    attrs = {k: v for k, v in data.items() if k not in reserved}
    with _lock, _conn() as c:
        pid = data.get("productId")
        if pid and c.execute("SELECT 1 FROM products WHERE product_id=?", (pid,)).fetchone():
            old = c.execute("SELECT detail FROM products WHERE product_id=?", (pid,)).fetchone()
            detail = data.get("detail") or (json.loads(old["detail"]) if old["detail"] else None)
            c.execute("UPDATE products SET name=?, price=?, attrs=?, features=?, desc=?, hit_rate=?,"
                      " status=?, detail=?, updated_at=? WHERE product_id=?",
                      (data["name"], data["price"], json.dumps(attrs, ensure_ascii=False),
                       json.dumps(data.get("features", []), ensure_ascii=False),
                       data.get("desc", ""), data.get("hitRate", 0.5),
                       data.get("status", "active"),
                       json.dumps(detail, ensure_ascii=False) if detail else None, now, pid))
            return pid, "updated"
        pid = data.get("productId") or (f"INS{uuid.uuid4().hex[:4].upper()}" if industry == "insurance"
                                        else f"M{uuid.uuid4().hex[:4].upper()}" if industry == "mall"
                                        else f"PKG{uuid.uuid4().hex[:4].upper()}")
        detail = data.get("detail") or {"highlights": data.get("features", []),
                                        "responsibilities": [], "suitable": "", "faq": [], "sections": []}
        c.execute("INSERT INTO products(product_id, industry, name, price, attrs, features, desc,"
                  " hit_rate, detail, status, created_at, updated_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
                  (pid, industry, data["name"], data["price"],
                   json.dumps(attrs, ensure_ascii=False),
                   json.dumps(data.get("features", []), ensure_ascii=False),
                   data.get("desc", ""), data.get("hitRate", 0.5),
                   json.dumps(detail, ensure_ascii=False),
                   data.get("status", "active"), now, now))
        return pid, "created"

def delete_product(product_id):
    with _lock, _conn() as c:
        return c.execute("DELETE FROM products WHERE product_id=?", (product_id,)).rowcount > 0

# ================================================================ 用户画像
def _row_to_profile(r):
    return {"customerId": r["customer_id"], "name": r["name"], "phone": r["phone"],
            "industry": r["industry"], "tags": json.loads(r["tags"] or "[]"),
            "intentLevel": r["intent_level"], "note": r["note"],
            "salesId": r["sales_id"], "customerType": r["customer_type"],
            "createdAt": r["created_at"], "updatedAt": r["updated_at"]}

def list_profiles(industry=None, keyword=None, sales_id=None):
    with _lock, _conn() as c:
        q, args = "SELECT * FROM profiles WHERE 1=1", []
        if industry:
            q += " AND industry=?"; args.append(industry)
        if keyword:
            q += " AND (name LIKE ? OR customer_id LIKE ? OR note LIKE ?)"
            args += [f"%{keyword}%"] * 3
        if sales_id:
            q += " AND sales_id=?"; args.append(sales_id)
        q += " ORDER BY updated_at DESC"
        return [_row_to_profile(r) for r in c.execute(q, args)]

def get_profile(customer_id):
    with _lock, _conn() as c:
        r = c.execute("SELECT * FROM profiles WHERE customer_id=?", (customer_id,)).fetchone()
        return _row_to_profile(r) if r else None

def upsert_profile(data):
    now = f"{datetime.now():%Y-%m-%d %H:%M:%S}"
    with _lock, _conn() as c:
        cid = data.get("customerId")
        if cid and c.execute("SELECT 1 FROM profiles WHERE customer_id=?", (cid,)).fetchone():
            c.execute("UPDATE profiles SET name=?, phone=?, industry=?, tags=?, intent_level=?,"
                      " note=?, sales_id=?, customer_type=?, updated_at=? WHERE customer_id=?",
                      (data["name"], data.get("phone", ""), data.get("industry", "insurance"),
                       json.dumps(data.get("tags", []), ensure_ascii=False),
                       data.get("intentLevel", "B"), data.get("note", ""),
                       data.get("salesId"), data.get("customerType", "普通客户"), now, cid))
            return cid, "updated"
        cid = data.get("customerId") or f"C{uuid.uuid4().hex[:4].upper()}"
        c.execute("INSERT INTO profiles(customer_id,name,phone,industry,tags,intent_level,note,"
                  "sales_id,customer_type,created_at,updated_at) VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                  (cid, data["name"], data.get("phone", ""), data.get("industry", "insurance"),
                   json.dumps(data.get("tags", []), ensure_ascii=False),
                   data.get("intentLevel", "B"), data.get("note", ""),
                   data.get("salesId"), data.get("customerType", "普通客户"), now, now))
        return cid, "created"

def delete_profile(customer_id):
    with _lock, _conn() as c:
        return c.execute("DELETE FROM profiles WHERE customer_id=?", (customer_id,)).rowcount > 0

def merge_profile_from_chat(industry, tags, customer_id=None, sales_id=None):
    """对话画像标签沉淀：优先指定客户，其次该销售名下最近画像，其次行业最近画像。"""
    if not tags:
        return None
    now = f"{datetime.now():%Y-%m-%d %H:%M:%S}"
    with _lock, _conn() as c:
        if customer_id:
            r = c.execute("SELECT customer_id, tags FROM profiles WHERE customer_id=?",
                          (customer_id,)).fetchone()
        elif sales_id:
            r = c.execute("SELECT customer_id, tags FROM profiles WHERE industry=? AND sales_id=?"
                          " ORDER BY updated_at DESC LIMIT 1", (industry, sales_id)).fetchone()
        else:
            r = c.execute("SELECT customer_id, tags FROM profiles WHERE industry=?"
                          " ORDER BY updated_at DESC LIMIT 1", (industry,)).fetchone()
        if not r:
            return None
        old = json.loads(r["tags"] or "[]")
        merged = list(dict.fromkeys(old + list(tags)))
        c.execute("UPDATE profiles SET tags=?, updated_at=? WHERE customer_id=?",
                  (json.dumps(merged, ensure_ascii=False), now, r["customer_id"]))
        return {"customerId": r["customer_id"], "tags": merged}

# ================================================================ 交流日志
def log_chat(session_id, industry, role, text, slots=None, recommendations=None,
             customer_id=None, sales_id=None, customer_type=None, source="text"):
    with _lock, _conn() as c:
        c.execute("INSERT INTO chat_logs(session_id, industry, role, text, slots,"
                  " recommendations, customer_id, sales_id, customer_type, source, created_at)"
                  " VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                  (session_id, industry, role, text,
                   json.dumps(slots, ensure_ascii=False) if slots else None,
                   json.dumps(recommendations, ensure_ascii=False) if recommendations else None,
                   customer_id, sales_id, customer_type, source,
                   f"{datetime.now():%Y-%m-%d %H:%M:%S}"))

def list_logs(session_id=None, industry=None, keyword=None, sales_id=None,
              customer_id=None, customer_type=None, start=None, end=None, page=1, size=20):
    with _lock, _conn() as c:
        q, args = "SELECT * FROM chat_logs WHERE 1=1", []
        if session_id:
            q += " AND session_id=?"; args.append(session_id)
        if industry:
            q += " AND industry=?"; args.append(industry)
        if keyword:
            q += " AND text LIKE ?"; args.append(f"%{keyword}%")
        if sales_id:
            # 销售视图：自己绑定的消息 + 未绑定销售的消费者消息（可接手）
            q += " AND (sales_id=? OR sales_id IS NULL)"; args.append(sales_id)
        if customer_id:
            q += " AND (customer_id=? OR customer_id IN (SELECT customer_id FROM profiles WHERE name=?))"
            args += [customer_id, customer_id]
        if customer_type:
            q += " AND customer_type=?"; args.append(customer_type)
        if start:
            q += " AND created_at>=?"; args.append(start)
        if end:
            q += " AND created_at<=?"; args.append(end + " 23:59:59" if len(end) == 10 else end)
        total = c.execute(f"SELECT COUNT(*) FROM ({q})", args).fetchone()[0]
        q += " ORDER BY id DESC LIMIT ? OFFSET ?"
        rows = c.execute(q, args + [size, (page - 1) * size]).fetchall()
        items = [{"id": r["id"], "sessionId": r["session_id"], "industry": r["industry"],
                  "role": r["role"], "text": r["text"],
                  "slots": json.loads(r["slots"]) if r["slots"] else None,
                  "recommendations": json.loads(r["recommendations"]) if r["recommendations"] else None,
                  "customerId": r["customer_id"], "salesId": r["sales_id"],
                  "customerType": r["customer_type"], "source": r["source"],
                  "createdAt": r["created_at"]} for r in rows]
        return {"total": total, "page": page, "size": size, "list": items}

def list_sessions(industry=None, sales_id=None, page=1, size=10):
    """会话列表。sales_id 视图 = 自己绑定的会话 + 尚未绑定销售的会话（可接手）。"""
    with _lock, _conn() as c:
        cond, args = [], []
        if industry:
            cond.append("industry=?"); args.append(industry)
        if sales_id:
            cond.append("(sales_id=? OR sales_id IS NULL)"); args.append(sales_id)
        where = (" AND " + " AND ".join(cond)) if cond else ""
        q = ("SELECT session_id, industry, sales_id, customer_type, MAX(created_at) AS last_at,"
             " COUNT(*) AS turns, SUM(CASE WHEN role='user' THEN 1 ELSE 0 END) AS user_turns"
             " FROM chat_logs WHERE 1=1" + where +
             " GROUP BY session_id ORDER BY last_at DESC LIMIT ? OFFSET ?")
        rows = c.execute(q, args + [size, (page - 1) * size]).fetchall()
        total = c.execute("SELECT COUNT(*) FROM (SELECT DISTINCT session_id FROM chat_logs WHERE 1=1" +
                          where + ")", args).fetchone()[0]
        return {"total": total, "page": page, "size": size,
                "list": [{"sessionId": r["session_id"], "industry": r["industry"],
                          "salesId": r["sales_id"], "customerType": r["customer_type"],
                          "lastAt": r["last_at"], "turns": r["turns"],
                          "userTurns": r["user_turns"]} for r in rows]}

def stats(sales_id=None):
    with _lock, _conn() as c:
        today = f"{datetime.now():%Y-%m-%d}"
        cond = " AND sales_id=?" if sales_id else ""
        args = (sales_id,) if sales_id else ()
        return {
            "products": {r["industry"]: r["n"] for r in c.execute(
                "SELECT industry, COUNT(*) AS n FROM products WHERE status='active' GROUP BY industry")},
            "profiles": c.execute("SELECT COUNT(*) FROM profiles" +
                                  (" WHERE sales_id=?" if sales_id else ""), args).fetchone()[0],
            "sessions": c.execute("SELECT COUNT(DISTINCT session_id) FROM chat_logs WHERE 1=1" + cond, args).fetchone()[0],
            "logsToday": c.execute("SELECT COUNT(*) FROM chat_logs WHERE created_at LIKE ?" + cond,
                                   (today + "%",) + args).fetchone()[0],
            "voiceLogs": c.execute("SELECT COUNT(*) FROM chat_logs WHERE source='voice'" + cond, args).fetchone()[0],
        }

# ================================================================ 分析要点规则
def list_rules(scene=None, enabled_only=False):
    with _lock, _conn() as c:
        q, args = "SELECT * FROM analysis_rules WHERE 1=1", []
        if scene:
            q += " AND scene=?"; args.append(scene)
        if enabled_only:
            q += " AND enabled=1"
        q += " ORDER BY scene, id"
        return [{"id": r["id"], "scene": r["scene"], "title": r["title"],
                 "content": r["content"], "enabled": bool(r["enabled"]),
                 "updatedAt": r["updated_at"]} for r in c.execute(q, args)]

def upsert_rule(data):
    now = f"{datetime.now():%Y-%m-%d %H:%M:%S}"
    with _lock, _conn() as c:
        if data.get("id"):
            c.execute("UPDATE analysis_rules SET title=?, content=?, enabled=?, updated_at=? WHERE id=?",
                      (data["title"], data["content"], 1 if data.get("enabled", True) else 0, now, data["id"]))
            return data["id"], "updated"
        cur = c.execute("INSERT INTO analysis_rules(scene,title,content,enabled,updated_at)"
                        " VALUES(?,?,?,1,?)", (data["scene"], data["title"], data["content"], now))
        return cur.lastrowid, "created"

def delete_rule(rule_id):
    with _lock, _conn() as c:
        return c.execute("DELETE FROM analysis_rules WHERE id=?", (rule_id,)).rowcount > 0

# ================================================================ 设置
def get_setting(key):
    with _lock, _conn() as c:
        r = c.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
        return r["value"] if r else None

def get_settings(keys=None):
    with _lock, _conn() as c:
        q = "SELECT key, value FROM settings" + (" WHERE key IN (%s)" % ",".join("?" * len(keys)) if keys else "")
        return {r["key"]: r["value"] for r in c.execute(q, keys or ())}

def set_settings(pairs):
    now = f"{datetime.now():%Y-%m-%d %H:%M:%S}"
    with _lock, _conn() as c:
        for k, v in pairs.items():
            c.execute("INSERT INTO settings(key,value,updated_at) VALUES(?,?,?)"
                      " ON CONFLICT(key) DO UPDATE SET value=?, updated_at=?",
                      (k, v, now, v, now))

# ================================================================ 话术助手：个人风格名片
DEFAULT_SCRIPT_PERSONA = {
    "salutation": "您好",
    "emojiStyle": "none",   # none / light
    "signature": "",
    "toneNote": "",
}

def get_script_persona(username):
    raw = get_setting(f"script_persona:{username}")
    res = dict(DEFAULT_SCRIPT_PERSONA)
    if raw:
        try:
            saved = json.loads(raw)
            if isinstance(saved, dict):
                for k in DEFAULT_SCRIPT_PERSONA:
                    if saved.get(k) is not None:
                        res[k] = str(saved[k])
        except Exception:
            pass
    if res["emojiStyle"] not in ("none", "light"):
        res["emojiStyle"] = "none"
    return res

def save_script_persona(username, data):
    data = data or {}
    persona = {
        "salutation": str(data.get("salutation", DEFAULT_SCRIPT_PERSONA["salutation"])).strip()[:20] or "您好",
        "emojiStyle": "light" if data.get("emojiStyle") == "light" else "none",
        "signature": str(data.get("signature", "")).strip()[:40],
        "toneNote": str(data.get("toneNote", "")).strip()[:120],
    }
    set_settings({f"script_persona:{username}": json.dumps(persona, ensure_ascii=False)})
    return persona

# ================================================================ 数字分身（Duix-Avatar）
def _row_to_avatar(r):
    return {"avatarId": r["avatar_id"], "salesId": r["sales_id"], "name": r["name"],
            "videoUrl": r["video_url"], "audioUrl": r["audio_url"],
            "voiceRef": json.loads(r["voice_ref"]) if r["voice_ref"] else None,
            "status": r["status"], "createdAt": r["created_at"], "updatedAt": r["updated_at"]}

def list_avatars(sales_id=None, include_off=False):
    with _lock, _conn() as c:
        q, args = "SELECT * FROM avatars WHERE 1=1", []
        if sales_id:
            q += " AND sales_id=?"; args.append(sales_id)
        if not include_off:
            q += " AND status='active'"
        q += " ORDER BY id DESC"
        return [_row_to_avatar(r) for r in c.execute(q, args)]

def get_avatar(avatar_id):
    with _lock, _conn() as c:
        r = c.execute("SELECT * FROM avatars WHERE avatar_id=?", (avatar_id,)).fetchone()
        return _row_to_avatar(r) if r else None

def upsert_avatar(data):
    now = f"{datetime.now():%Y-%m-%d %H:%M:%S}"
    with _lock, _conn() as c:
        aid = data.get("avatarId")
        if aid and c.execute("SELECT 1 FROM avatars WHERE avatar_id=?", (aid,)).fetchone():
            c.execute("UPDATE avatars SET sales_id=?, name=?, video_url=?, audio_url=?,"
                      " voice_ref=?, status=?, updated_at=? WHERE avatar_id=?",
                      (data["salesId"], data["name"], data.get("videoUrl", ""),
                       data.get("audioUrl", ""),
                       json.dumps(data["voiceRef"], ensure_ascii=False) if data.get("voiceRef") else None,
                       data.get("status", "active"), now, aid))
            return aid, "updated"
        aid = aid or f"AV{uuid.uuid4().hex[:4].upper()}"
        c.execute("INSERT INTO avatars(avatar_id, sales_id, name, video_url, audio_url,"
                  " voice_ref, status, created_at, updated_at) VALUES(?,?,?,?,?,?,?,?,?)",
                  (aid, data["salesId"], data["name"], data.get("videoUrl", ""),
                   data.get("audioUrl", ""),
                   json.dumps(data["voiceRef"], ensure_ascii=False) if data.get("voiceRef") else None,
                   data.get("status", "active"), now, now))
        return aid, "created"

def delete_avatar(avatar_id):
    with _lock, _conn() as c:
        return c.execute("DELETE FROM avatars WHERE avatar_id=?", (avatar_id,)).rowcount > 0

# ================================================================ 分身合成任务
def _row_to_task(r):
    return {"taskId": r["task_id"], "avatarId": r["avatar_id"], "salesId": r["sales_id"],
            "text": r["text"], "videoPath": r["video_path"], "state": r["state"],
            "progress": r["progress"], "error": r["error"],
            "createdAt": r["created_at"], "updatedAt": r["updated_at"]}

def create_task(avatar_id, sales_id, text):
    tid = f"T{uuid.uuid4().hex[:10].upper()}"
    now = f"{datetime.now():%Y-%m-%d %H:%M:%S}"
    with _lock, _conn() as c:
        c.execute("INSERT INTO avatar_tasks(task_id, avatar_id, sales_id, text, state,"
                  " created_at, updated_at) VALUES(?,?,?,?,?,?,?)",
                  (tid, avatar_id, sales_id, text, "pending", now, now))
    return tid

def update_task(tid, **fields):
    now = f"{datetime.now():%Y-%m-%d %H:%M:%S}"
    with _lock, _conn() as c:
        for k in ("state", "progress", "video_path", "error"):
            if k in fields:
                c.execute(f"UPDATE avatar_tasks SET {k}=?, updated_at=? WHERE task_id=?",
                          (fields[k], now, tid))

def get_task(tid):
    with _lock, _conn() as c:
        r = c.execute("SELECT * FROM avatar_tasks WHERE task_id=?", (tid,)).fetchone()
        return _row_to_task(r) if r else None

def list_tasks(sales_id=None, avatar_id=None, limit=20):
    with _lock, _conn() as c:
        q, args = "SELECT * FROM avatar_tasks WHERE 1=1", []
        if sales_id:
            q += " AND sales_id=?"; args.append(sales_id)
        if avatar_id:
            q += " AND avatar_id=?"; args.append(avatar_id)
        q += " ORDER BY id DESC LIMIT ?"
        return [_row_to_task(r) for r in c.execute(q, args + [limit])]
