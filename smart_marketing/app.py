# -*- coding: utf-8 -*-
"""
智慧营销助手 · 保险企业智慧营销 + 线上商城导购（讯飞智慧营销助手模式）
- 主客群：保险企业（产品推荐/话术/质检）、线上商城导购（3D虚拟IP导购员）
- 运营商套餐保留为行业子对象 industry=telecom
- 语音识别：vosk 开源离线中文模型（可替换为讯飞 ASR，接口契约不变）
- 接口总则沿用 demand/04：/api/v1、JSON、统一错误码
"""
import json
import random
import re
import time
import uuid
import wave
from pathlib import Path

from flask import Flask, jsonify, request, send_from_directory

BASE = Path(__file__).resolve().parent
app = Flask(__name__, static_folder=None)

# ================================================================ 通用响应
def ok(data=None):
    return jsonify({"code": 0, "message": "success", "data": data})

def err(code, message, detail=None):
    body = {"code": code, "message": message}
    if detail:
        body["detail"] = detail
    return jsonify(body), code

@app.errorhandler(404)
def not_found(_):
    return err(404, "资源不存在")

@app.errorhandler(405)
def method_not_allowed(_):
    return err(405, "请求方法不允许")

@app.errorhandler(Exception)
def server_error(e):
    return err(500, f"服务内部异常: {e}")

# ================================================================ 业务数据：保险（主客群）
INSURANCE_PRODUCTS = [
    {"productId": "INS001", "name": "康宁重疾守护", "type": "重疾险", "premium": 6000,
     "coverage": 50, "ageMin": 0, "ageMax": 60, "payYears": 20, "term": "终身",
     "hitRate": 0.62, "features": ["重疾多次赔付", "轻症豁免保费", "终身保障"],
     "desc": "年缴6000元，重疾保额50万，重疾最多3次赔付，轻症豁免后续保费，保障终身。"},
    {"productId": "INS002", "name": "达尔文6号重疾", "type": "重疾险", "premium": 3500,
     "coverage": 30, "ageMin": 0, "ageMax": 55, "payYears": 30, "term": "保至70岁",
     "hitRate": 0.58, "features": ["高性价比", "重疾额外赔", "中症赔付"],
     "desc": "年缴3500元，重疾保额30万，60岁前重疾额外赔80%，保至70周岁。"},
    {"productId": "INS003", "name": "少儿重疾无忧", "type": "重疾险", "premium": 1200,
     "coverage": 30, "ageMin": 0, "ageMax": 17, "payYears": 20, "term": "保30年",
     "hitRate": 0.66, "features": ["少儿特疾双倍赔", "白血病额外赔", "保费低"],
     "desc": "年缴1200元，重疾保额30万，15种少儿特疾双倍赔付，含白血病额外给付。"},
    {"productId": "INS004", "name": "百万医疗旗舰", "type": "医疗险", "premium": 300,
     "coverage": 200, "ageMin": 0, "ageMax": 65, "payYears": 1, "term": "一年期续保",
     "hitRate": 0.71, "features": ["200万保额", "含质子重离子", "住院垫付"],
     "desc": "年缴300元，医疗保额200万，含质子重离子治疗与住院费用垫付。"},
    {"productId": "INS005", "name": "中端医疗尊享", "type": "医疗险", "premium": 1500,
     "coverage": 100, "ageMin": 0, "ageMax": 65, "payYears": 1, "term": "一年期续保",
     "hitRate": 0.52, "features": ["0免赔", "特需部就医", "门诊报销"],
     "desc": "年缴1500元，医疗保额100万，0免赔额，可使用医院特需部与门诊报销。"},
    {"productId": "INS006", "name": "综合意外守护", "type": "意外险", "premium": 158,
     "coverage": 50, "ageMin": 0, "ageMax": 65, "payYears": 1, "term": "一年期",
     "hitRate": 0.68, "features": ["意外身故50万", "意外医疗0免赔", "含猝死责任"],
     "desc": "年缴158元，意外身故/伤残保额50万，意外医疗0免赔，含猝死保障。"},
    {"productId": "INS007", "name": "孝心安老年意外", "type": "意外险", "premium": 300,
     "coverage": 20, "ageMin": 50, "ageMax": 85, "payYears": 1, "term": "一年期",
     "hitRate": 0.49, "features": ["高龄可投", "骨折津贴", "意外医疗"],
     "desc": "年缴300元，50至85岁可投，意外保额20万，含意外骨折住院津贴。"},
    {"productId": "INS008", "name": "教育金年金计划", "type": "教育金", "premium": 12000,
     "coverage": 0, "ageMin": 0, "ageMax": 12, "payYears": 10, "term": "至25岁",
     "hitRate": 0.44, "features": ["大学教育金", "保费豁免", "满期给付"],
     "desc": "年缴12000元缴10年，孩子18至21岁每年领取大学教育金，25岁满期给付。"},
    {"productId": "INS009", "name": "养老年金至尊", "type": "养老年金", "premium": 10000,
     "coverage": 0, "ageMin": 18, "ageMax": 55, "payYears": 15, "term": "终身领取",
     "hitRate": 0.47, "features": ["60岁起领", "保证领取20年", "活多久领多久"],
     "desc": "年缴10000元缴15年，60岁起每年领取养老金，保证领取20年。"},
    {"productId": "INS010", "name": "定期寿险安家", "type": "寿险", "premium": 800,
     "coverage": 100, "ageMin": 18, "ageMax": 55, "payYears": 30, "term": "保30年",
     "hitRate": 0.53, "features": ["百万保额", "房贷保障", "健康告知宽松"],
     "desc": "年缴800元，身故/全残保额100万，保30年，适合有房贷家庭支柱。"},
]

INS_RULES = [
    {"code": "budget",   "label": "年缴预算(元)", "op": "range", "value": [0.7, 1.3], "weight": 3, "hard": False,
     "reason": "保费在客户预算浮动区间内"},
    {"code": "coverage", "label": "保额需求(万)",  "op": "gte", "weight": 3, "hard": False, "reason": "保额满足需求"},
    {"code": "type",     "label": "险种类型",      "op": "eq",  "weight": 2, "hard": True,  "reason": "险种符合客户指定"},
    {"code": "age",      "label": "投保年龄",      "op": "age", "weight": 2, "hard": True,  "reason": "投保年龄在承保范围内"},
]

# ================================================================ 业务数据：线上商城（导购主客群）
MALL_PRODUCTS = [
    {"productId": "M001", "name": "智能保温杯 Pro", "category": "数码家电", "price": 99,
     "forWho": ["父母", "朋友"], "rating": 4.8, "sales": 21000, "hitRate": 0.6,
     "features": ["316不锈钢", "温度显示", "12小时保温"],
     "desc": "99元，316不锈钢内胆，LED温度显示，保温12小时，送父母长辈很实用。"},
    {"productId": "M002", "name": "智能手环 8 便携版", "category": "数码家电", "price": 249,
     "forWho": ["朋友", "爱人"], "rating": 4.7, "sales": 45000, "hitRate": 0.65,
     "features": ["心率血氧", "120种运动", "14天续航"],
     "desc": "249元，支持心率血氧监测与120种运动模式，14天长续航。"},
    {"productId": "M003", "name": "羊绒围巾礼盒装", "category": "服饰家居", "price": 399,
     "forWho": ["父母", "爱人"], "rating": 4.9, "sales": 8600, "hitRate": 0.57,
     "features": ["100%羊绒", "礼盒包装", "四季通用"],
     "desc": "399元，100%山羊绒，精美礼盒包装，送父母或爱人体面大方。"},
    {"productId": "M004", "name": "儿童大颗粒积木 500件", "category": "母婴玩具", "price": 159,
     "forWho": ["儿童"], "rating": 4.8, "sales": 32000, "hitRate": 0.61,
     "features": ["大颗粒安全", "益智拼搭", "收纳盒装"],
     "desc": "159元，500件大颗粒安全积木，锻炼动手与空间思维，含收纳盒。"},
    {"productId": "M005", "name": "焕活护肤礼盒", "category": "美妆个护", "price": 599,
     "forWho": ["爱人", "朋友"], "rating": 4.6, "sales": 12000, "hitRate": 0.54,
     "features": ["水乳霜三件套", "专柜小样", "限定礼盒"],
     "desc": "599元，水乳霜三件套护肤礼盒，附专柜小样与限定包装。"},
    {"productId": "M006", "name": "颈椎按摩仪 家用款", "category": "健康电器", "price": 899,
     "forWho": ["父母"], "rating": 4.7, "sales": 9800, "hitRate": 0.5,
     "features": ["恒温热敷", "低频脉冲", "APP遥控"],
     "desc": "899元，恒温热敷加低频脉冲按摩，APP遥控，孝敬父母的好选择。"},
    {"productId": "M007", "name": "真无线降噪耳机", "category": "数码家电", "price": 499,
     "forWho": ["朋友", "爱人"], "rating": 4.8, "sales": 56000, "hitRate": 0.63,
     "features": ["42dB降噪", "LDAC高解析", "36小时续航"],
     "desc": "499元，42dB深度降噪，LDAC高解析音质，总续航36小时。"},
    {"productId": "M008", "name": "静音破壁机 1.75L", "category": "厨房电器", "price": 1299,
     "forWho": ["父母", "爱人"], "rating": 4.9, "sales": 6700, "hitRate": 0.45,
     "features": ["降噪罩", "12大功能", "免洗一键"],
     "desc": "1299元，降噪罩设计静音破壁，12大功能，一键免洗。"},
]

MALL_RULES = [
    {"code": "budget",   "label": "预算(元)",   "op": "lte", "weight": 3, "hard": False, "reason": "价格在预算内"},
    {"code": "category", "label": "品类",       "op": "eq",  "weight": 2, "hard": True,  "reason": "品类符合客户指定"},
    {"code": "forWho",   "label": "送礼对象",   "op": "in",  "weight": 2, "hard": False, "reason": "适合该送礼对象"},
    {"code": "rating",   "label": "好评率",     "op": "gte", "value": 4.7, "weight": 1, "hard": False, "reason": "平台好评率高"},
]

# ================================================================ 业务数据：运营商（保留子对象）
TELECOM_PACKAGES = [
    {"productId": "PKG0231", "name": "畅享套餐128", "fee": 128, "data": 30, "voice": 500,
     "broadband": 300, "tv": True, "terminals": 2, "contract": 24, "hitRate": 0.62,
     "features": ["大流量", "含宽带", "电视权益", "副卡共享"],
     "desc": "月租128元，30GB流量加500分钟通话，含300M宽带与2张副卡，合约24个月。"},
    {"productId": "PKG0108", "name": "畅享套餐108", "fee": 108, "data": 20, "voice": 300,
     "broadband": 0, "tv": False, "terminals": 1, "contract": 12, "hitRate": 0.55,
     "features": ["中流量", "灵活合约"],
     "desc": "月租108元，20GB流量加300分钟通话，合约12个月。"},
    {"productId": "PKG0169", "name": "全家畅享169", "fee": 169, "data": 60, "voice": 1000,
     "broadband": 500, "tv": True, "terminals": 4, "contract": 24, "hitRate": 0.48,
     "features": ["家庭共享", "千兆宽带", "电视权益"],
     "desc": "月租169元，60GB流量加1000分钟通话，500M宽带与4张副卡共享，合约24个月。"},
    {"productId": "PKG0089", "name": "轻量卡89", "fee": 89, "data": 10, "voice": 100,
     "broadband": 0, "tv": False, "terminals": 1, "contract": 0, "hitRate": 0.40,
     "features": ["低价", "无合约"],
     "desc": "月租89元，10GB流量加100分钟通话，无合约期。"},
]

TELECOM_RULES = [
    {"code": "budget", "label": "月预算(元)", "op": "range", "value": [0.8, 1.1], "weight": 3, "hard": False,
     "reason": "资费在预算浮动区间内"},
    {"code": "data", "label": "月流量(GB)", "op": "gte", "weight": 3, "hard": False, "reason": "流量满足需求"},
    {"code": "broadband", "label": "宽带(M)", "op": "gte", "weight": 2, "hard": True, "reason": "须含达标宽带"},
    {"code": "terminals", "label": "副卡张数", "op": "gte", "weight": 2, "hard": True, "reason": "副卡数须满足"},
]

INDUSTRIES = {
    "insurance": {"label": "保险企业", "rules": INS_RULES, "products": INSURANCE_PRODUCTS},
    "mall":      {"label": "线上商城", "rules": MALL_RULES, "products": MALL_PRODUCTS},
    "telecom":   {"label": "运营商套餐", "rules": TELECOM_RULES, "products": TELECOM_PACKAGES},
}

# ---------------- 后台数据层：启动建库播种，业务数据以 DB 为准（内置数据仅作种子）----------------
import db as store
import llm
store.init_db({"insurance": INSURANCE_PRODUCTS, "mall": MALL_PRODUCTS, "telecom": TELECOM_PACKAGES})

def get_products(industry):
    """产品从数据库读取（含后台新增/上下架），库为空时回退内置数据。"""
    prods = store.list_products(industry)
    return prods if prods else INDUSTRIES[industry]["products"]

def find_product(industry, product_id):
    prod = next((p for p in get_products(industry) if p["productId"] == product_id), None)
    if not prod:
        prod = next((p for p in INDUSTRIES[industry]["products"] if p["productId"] == product_id), None)
    return prod

# ================================================================ 登录与权限（三角色）
# sales: 接待分析/交流记录/话术/质检/看板/维护自己的客户画像
# consumer: 语音导购/产品推荐/产品详情
# admin: 全部 + 管理后台
@app.post("/api/v1/auth/login")
def api_login():
    body = request.get_json(silent=True) or {}
    username = (body.get("username") or "").strip()
    password = (body.get("password") or "").strip()
    if not username or not password:
        return err(400, "参数校验失败", {"username": "用户名与密码必填"})
    user, pwd = store.get_user(username)
    if not user or pwd != password:
        return err(401, "用户名或密码错误")
    token = store.issue_token(username, user["role"])
    return ok({"token": token, "username": user["username"],
               "role": user["role"], "displayName": user["displayName"]})

@app.get("/api/v1/auth/me")
def api_me():
    auth = request.headers.get("Authorization", "").replace("Bearer ", "").strip()
    info = store.resolve_token(auth)
    if not info:
        return err(401, "令牌缺失或过期")
    user, _ = store.get_user(info["username"])
    return ok({**user, "salesId": info["username"]})

def current_user(required=None):
    """解析当前登录用户。required: 'admin' 或角色列表。返回 (user_info, err_response)。"""
    auth = request.headers.get("Authorization", "").replace("Bearer ", "").strip()
    info = store.resolve_token(auth)
    if not info:
        return None, err(401, "令牌缺失或过期")
    if required:
        roles = [required] if isinstance(required, str) else required
        if info["role"] not in roles:
            return None, err(403, "无权限或超出数据范围")
    return info, None

def admin_guard():
    """管理接口双重鉴权：登录态 + admin 角色（兼容旧 Bearer admin-2026 直连）。"""
    auth = request.headers.get("Authorization", "").replace("Bearer ", "").strip()
    if auth == "admin-2026":
        return None
    info = store.resolve_token(auth)
    if info and info["role"] == "admin":
        return None
    return err(401, "令牌缺失或过期")

# ================================================================ 规则引擎（概设8.3：规则匹配→筛选评分→分级排序）
def _match_rule(rule, prod, want):
    target = want.get(rule["code"])
    if target in (None, "", False):
        return False, None
    if rule["op"] == "gte":
        cur = prod.get(rule["code"], 0)
        return (True, None) if cur >= target else (False, f"{rule['label']}需{target}，产品仅{cur}")
    if rule["op"] == "lte":
        cur = prod.get(rule["code"], 0)
        return (True, None) if cur <= target else (False, f"价格{cur}元超预算{target}元")
    if rule["op"] == "range":
        lo, hi = rule["value"]
        cur = prod.get("premium") or prod.get("fee") or prod.get("price")
        if lo * target <= cur <= hi * target:
            return True, None
        diff = cur - target
        return False, f"{rule['label']}为{cur}元，{'高于' if diff > 0 else '低于'}预算{target}元"
    if rule["op"] == "eq":
        cur = prod.get(rule["code"])
        if isinstance(target, bool):
            okm = bool(cur) == target
        else:
            okm = str(cur) == str(target) or target in (cur if isinstance(cur, list) else [cur])
        return (True, None) if okm else (False, f"{rule['label']}不符")
    if rule["op"] == "in":
        cur = prod.get(rule["code"], [])
        return (True, None) if target in cur else (False, f"不适合{target}")
    if rule["op"] == "age":
        age = target
        return (True, None) if prod["ageMin"] <= age <= prod["ageMax"] else \
            (False, f"承保年龄{prod['ageMin']}-{prod['ageMax']}岁，客户{age}岁")
    return False, None

def recommend(industry, fields, top_n):
    cfg = INDUSTRIES[industry]
    products = get_products(industry)
    want = {f["code"]: f.get("value") for f in fields}
    results = []
    for prod in products:
        hit_rules, miss = [], []
        hard_fail = False
        total_w = hit_w = 0
        for rule in cfg["rules"]:
            total_w += rule["weight"]
            want_val = want.get(rule["code"])
            if rule["hard"] and want_val in (None, "", False):
                total_w -= rule["weight"]
                continue
            hit, why = _match_rule(rule, prod, want)
            if rule["hard"] and not hit:
                hard_fail = True
                miss.append(why)
                break
            if hit:
                hit_rules.append(rule["reason"])
                hit_w += rule["weight"]
            elif why:
                miss.append(why)
        if hard_fail:
            continue
        ratio = hit_w / total_w if total_w else 0
        level = 1 if ratio >= 0.75 else (2 if ratio >= 0.45 else 3)
        budget = want.get("budget")
        close = 1.0
        if budget:
            cur = prod.get("premium") or prod.get("fee") or prod.get("price") or 0
            close = max(0.0, 1 - abs(cur - budget) / max(budget, 1))
        sort_score = ratio * 100 + close * 10 + prod["hitRate"] * 5
        results.append({
            "productId": prod["productId"], "name": prod["name"],
            "price": prod.get("premium") or prod.get("fee") or prod.get("price"),
            "level": level, "rank": 0, "hitRules": hit_rules,
            "hitRatio": round(ratio, 2),
            "reason": "；".join(hit_rules[:3]) if hit_rules else (miss[:2] and "；".join(miss[:2]) or "基础匹配"),
            "_sort": sort_score,
        })
    results.sort(key=lambda r: (r["level"], -r["_sort"]))
    for i, r in enumerate(results[:top_n], 1):
        r["rank"] = i
        r.pop("_sort", None)
    return results[:top_n]

# ================================================================ 话术生成（概设8.3 + 八项增强能力）
SCRIPT_SCENES = {
    "pitch": "卖点推介",
    "icebreak": "破冰开场",
    "discovery": "需求挖掘",
    "objection": "异议处理",
    "closing": "促单逼单",
    "followup": "老客回访/续保",
}

OBJECTION_PRESETS = ["太贵了", "再考虑一下", "问问家人", "已有同类产品", "担心售后理赔"]

BANNED_REPLACEMENTS = [
    ("稳赚不赔", "按合同约定享有对应权益，具体以条款为准", "避免收益保证表述"),
    ("保本保息", "按条款约定给付", "禁止承诺保本保息"),
    ("无条件理赔", "符合条款约定条件即可按流程申请理赔", "禁止绝对化理赔承诺"),
    ("百分百", "在符合条件的情况下", "避免绝对化比例承诺"),
    ("永久免费", "在当前活动规则范围内享相应减免", "避免永久性承诺"),
    ("绝对", "相对来说更", "避免绝对化用语"),
    ("肯定能", "符合条件的话可以", "避免确定性承诺"),
    ("包赚", "按合同约定规则测算", "禁止承诺收益"),
    ("稳赚", "按条款规则享有", "禁止承诺收益"),
    ("最划算", "性价比较高", "避免极限词"),
    ("零风险", "风险相对可控", "避免零风险表述"),
]

SCRIPTS = {
    "insurance": {
        1: "您好！结合{concern}的保障需求，为您推荐「{name}」：{desc} "
           "这款产品的核心优势是{feature}，我可以帮您做一份详细的家庭保障计划，您看可以吗？",
        2: "这款「{name}」年缴{price}元，{desc}如果您对{concern}比较关注，这个方案在保障和保费之间比较均衡，可以先做一份计划书对比看看。",
        3: "另外还有一份「{name}」备选：{desc}适合预算有限、想先建立基础保障的客户，您也可以了解一下。",
    },
    "mall": {
        1: "亲，您看中的这款「{name}」{desc}它还有{feature}这些亮点，现在下单还有赠品和免邮活动，要我帮您加入购物车吗？",
        2: "这款「{name}」{price}元，{desc}如果您更看重{concern}，这件在同价位里口碑很不错，好评率很高。",
        3: "预算宽松的话还可以看看「{name}」：{desc}升级了{feature}，体验会更好一些。",
    },
    "telecom": {
        1: "您好！结合{concern}的需求，为您推荐「{name}」：{desc}现在办理还享受优惠活动，我可以帮您登记办理。",
        2: "这款「{name}」月租{price}元，{desc}如果您在意{concern}，这个方案比较均衡，可以先体验。",
        3: "另外还有一个「{name}」：{desc}适合想先低门槛试用的客户。",
    },
}

def _prod_price(prod):
    if not prod:
        return 0
    return prod.get("premium") or prod.get("fee") or prod.get("price") or 0

def _concern_label(industry, tags):
    return "、".join(tags[:2]) if tags else {
        "insurance": "家庭保障", "mall": "品质与性价比", "telecom": "流量与宽带"}.get(industry, "需求")

def _valid_numbers(prod, compare_prod=None):
    valid = set()
    for p in (prod, compare_prod):
        if not p:
            continue
        price = _prod_price(p)
        if price is not None:
            try:
                valid.add(str(int(float(price))))
            except Exception:
                pass
        for k in ("coverage", "data", "broadband", "contract", "payYears",
                  "ageMin", "ageMax", "terminals", "voice", "sales"):
            v = p.get(k)
            if v is not None:
                try:
                    valid.add(str(int(float(v))))
                except Exception:
                    pass
    return valid

def check_script_compliance(text, prod=None, compare_prod=None):
    """实时合规校验：数字一致性、敏感词、长度适配、口播时长。"""
    text = (text or "").strip()
    nums = set(re.findall(r"\d+", text))
    valid = _valid_numbers(prod, compare_prod)
    if prod or compare_prod:
        inconsistent = sorted(n for n in nums if n not in valid and int(n) > 600)
    else:
        inconsistent = []
    hits = []
    seen = set()
    # 按长词优先检测，避免“稳赚不赔”和“稳赚”重复命中同一位置
    scan = text
    for bad, _, _ in sorted(BANNED_REPLACEMENTS, key=lambda x: len(x[0]), reverse=True):
        if bad in scan:
            if bad not in seen:
                hits.append(bad)
                seen.add(bad)
            scan = scan.replace(bad, " " * len(bad))
    char_count = len(text)
    length_ok = 40 <= char_count <= 500
    speak_seconds = max(1, round(char_count / 4.2)) if char_count else 0
    return {
        "fieldConsistency": not inconsistent,
        "inconsistentNums": inconsistent,
        "sensitiveWords": hits,
        "lengthOk": length_ok,
        "charCount": char_count,
        "speakSeconds": speak_seconds,
        "passed": (not inconsistent) and (not hits) and length_ok,
    }

def fix_script_compliance(text, prod=None, compare_prod=None, industry="insurance"):
    """一键合规修复：LLM 优先，否则按规则替换违规表述。"""
    original = (text or "").strip()
    if not original:
        return {"text": "", "changes": [], "checks": check_script_compliance("", prod, compare_prod), "engine": "rule"}

    if llm.llm_configured():
        prod_info = ""
        if prod:
            prod_info += f"\n主推产品数据：{json.dumps({k: prod.get(k) for k in prod if k not in ('detail','attrs')}, ensure_ascii=False)}"
        if compare_prod:
            prod_info += f"\n对比产品数据：{json.dumps({k: compare_prod.get(k) for k in compare_prod if k not in ('detail','attrs')}, ensure_ascii=False)}"
        fixed = llm.chat([
            {"role": "system", "content":
                f"你是{INDUSTRIES.get(industry, {'label': '销售'})['label']}合规质检专家。"
                "请将以下销售话术改写为合规、自然、可发送的版本：消除所有绝对化/保本保息/稳赚不赔等违规承诺，"
                "确保所有产品数字严格符合产品数据，长度控制在 60-350 字。只输出改写后的话术正文。"},
            {"role": "user", "content": f"原话术：{original}{prod_info}"},
        ], max_tokens=700)
        if fixed:
            fixed_text = fixed.strip()
            checks = check_script_compliance(fixed_text, prod, compare_prod)
            changes = ["已由大模型完成合规改写"] if fixed_text != original else []
            return {"text": fixed_text, "changes": changes, "checks": checks, "engine": "llm"}

    updated = original
    changes = []
    for bad, good, reason in sorted(BANNED_REPLACEMENTS, key=lambda x: len(x[0]), reverse=True):
        if bad in updated:
            updated = updated.replace(bad, good)
            changes.append(f"「{bad}」→「{good}」（{reason}）")

    if len(updated) < 40:
        if prod:
            suffix = f" 关于「{prod['name']}」的具体保障与费用（{_prod_price(prod)}元），我可以发您一份详细说明方便核对，您看需要吗？"
        else:
            suffix = " 具体条款与适用条件以正式合同/页面说明为准，我可以发您详细资料方便对比核对，您看可以吗？"
        updated = updated.rstrip("。！？!") + "。" + suffix
        changes.append("已补充合规告知与推进句，满足建议长度")
    elif len(updated) > 500:
        updated = updated[:485].rstrip("，、；") + "…具体细节我发您卡片对比看。"
        changes.append("已精简至 500 字以内")

    checks = check_script_compliance(updated, prod, compare_prod)
    if not changes and not checks["fieldConsistency"]:
        changes.append(f"提示：检测到非产品字段大数字 {','.join(checks['inconsistentNums'])}，请人工核对")
    return {"text": updated, "changes": changes, "checks": checks, "engine": "rule"}

def _describe_persona_applied(persona):
    """返回本次实际生效的个人风格名片摘要标签。"""
    if not isinstance(persona, dict):
        return []
    applied = []
    sal = (persona.get("salutation") or "").strip()
    if sal and sal != "您好":
        applied.append(f"称呼「{sal}」")
    if persona.get("emojiStyle") == "light":
        applied.append("适度表情")
    tone = (persona.get("toneNote") or "").strip()
    if tone:
        applied.append(f"口癖「{tone[:18]}」")
    sig = (persona.get("signature") or "").strip()
    if sig:
        applied.append(f"署名「{sig}」")
    return applied

def _apply_persona(text, persona, include_signature=True):
    """把个人风格名片应用到话术文本（模板与 LLM 兜底均生效）。"""
    if not text or not isinstance(persona, dict):
        return text
    text = text.strip()
    sal = (persona.get("salutation") or "").strip()
    tone = (persona.get("toneNote") or "").strip()
    emoji_light = persona.get("emojiStyle") == "light"
    sig = (persona.get("signature") or "").strip()

    # 1. 口癖/风格备注（模板模式下也实际生效）
    if tone:
        if any(k in tone for k in ("口语", "简洁", "短句", "接地气", "直白")):
            text = (text.replace("为您推荐", "给您挑了")
                        .replace("综合您看重的", "看您重点关注")
                        .replace("为了帮您更精准匹配", "为了帮您更快挑到"))
        if any(k in tone for k in ("专业", "严谨", "数据", "理性")):
            if "客观" not in text and "条款" not in text and "对比" not in text:
                text = text.rstrip("。") + "（具体责任与数据均按正式资料核对。）"
        elif any(k in tone for k in ("热情", "亲切", "真诚", "温暖")):
            if "真心" not in text and "实在话" not in text:
                text = text.replace("您可以先看看", "说实在的，您可以先看看")
        # 短句/分段要求：按句号适度换行，增强阅读感
        if any(k in tone for k in ("短句", "分段", "换行")):
            parts = [p for p in re.split(r"(?<=[。！？])", text) if p.strip()]
            if len(parts) >= 2:
                text = "\n".join(p.strip() for p in parts[:4])
        # 如果用户输入了简短口头禅（且不包含纯指令词），自然融入结尾
        if 2 <= len(tone) <= 18 and not any(k in tone for k in ("短句", "分段", "换行", "专业", "严谨", "简洁", "少用", "多用")):
            if tone not in text:
                text = text.rstrip() + f" {tone}。"

    # 2. 称呼习惯：先剥离模板原有通用开场称呼，避免重复
    if sal and sal != "您好":
        text = re.sub(r"^(您好呀[！!，,。]?|您好[！!，,。]?|亲[！!，,。]?)\s*", "", text)
        if not text.startswith(sal):
            text = f"{sal}，{text}"

    # 3. 表情风格
    if emoji_light and "😊" not in text and "✨" not in text:
        if sal and text.startswith(f"{sal}，"):
            text = text.replace(f"{sal}，", f"{sal}😊，", 1)
        if "？" in text:
            idx = text.rfind("？")
            text = text[:idx + 1] + " ✨" + text[idx + 1:]
        else:
            text = text + " 😊"

    # 4. 结尾署名
    if include_signature and sig and sig not in text:
        text = text.rstrip() + f"\n—— {sig}"
    return text

def _build_comparison(industry, a, b):
    """生成双产品结构化对比。"""
    pa, pb = _prod_price(a), _prod_price(b)
    def fmt_diff(va, vb, unit="元"):
        if va == vb:
            return "相同"
        try:
            d = float(va) - float(vb)
            return f"{a['name']}高 {abs(int(d))}{unit}" if d > 0 else f"{b['name']}高 {abs(int(d))}{unit}"
        except Exception:
            return "有差异"

    rows = [
        {"dim": "价格/保费", "a": f"{pa}元", "b": f"{pb}元", "diff": fmt_diff(pa, pb, "元")},
    ]
    if industry == "insurance":
        ca, cb = a.get("coverage", 0), b.get("coverage", 0)
        rows.append({"dim": "保额", "a": f"{ca}万" if ca else "年金类", "b": f"{cb}万" if cb else "年金类",
                     "diff": fmt_diff(ca, cb, "万") if (ca and cb) else "保障形态不同"})
        rows.append({"dim": "保障期限", "a": str(a.get("term", "-")), "b": str(b.get("term", "-")),
                     "diff": "一致" if a.get("term") == b.get("term") else "期限不同"})
        rows.append({"dim": "缴费期", "a": f"{a.get('payYears', '-')}年", "b": f"{b.get('payYears', '-')}年",
                     "diff": "一致" if a.get("payYears") == b.get("payYears") else "缴费节奏不同"})
    elif industry == "mall":
        rows.append({"dim": "品类", "a": str(a.get("category", "-")), "b": str(b.get("category", "-")),
                     "diff": "同品类" if a.get("category") == b.get("category") else "跨品类"})
        rows.append({"dim": "评分", "a": str(a.get("rating", "-")), "b": str(b.get("rating", "-")),
                     "diff": "相近"})
    else:
        rows.append({"dim": "流量", "a": f"{a.get('data', 0)}G", "b": f"{b.get('data', 0)}G",
                     "diff": fmt_diff(a.get("data", 0), b.get("data", 0), "G")})
        rows.append({"dim": "宽带", "a": f"{a.get('broadband', 0)}M", "b": f"{b.get('broadband', 0)}M",
                     "diff": fmt_diff(a.get("broadband", 0), b.get("broadband", 0), "M")})
    rows.append({"dim": "核心卖点", "a": "、".join((a.get("features") or [])[:2]),
                 "b": "、".join((b.get("features") or [])[:2]), "diff": "侧重点不同"})

    cheaper, pricier = (a, b) if pa <= pb else (b, a)
    advice = f"预算优先选「{cheaper['name']}」（{_prod_price(cheaper)}元），看重更强配置/保障优先考虑「{pricier['name']}」（{_prod_price(pricier)}元）。"
    return {
        "primary": {"productId": a["productId"], "name": a["name"], "price": pa},
        "secondary": {"productId": b["productId"], "name": b["name"], "price": pb},
        "rows": rows,
        "advice": advice,
    }

def _build_objection_structure(industry, prod, objection_tag, customer_quote):
    """生成异议三段式拆解：共情缓冲 → 拆解化解 → 轻推进。"""
    price = _prod_price(prod)
    name = prod["name"]
    feat = "、".join((prod.get("features") or [])[:2]) or "实用保障"
    tag = objection_tag or "再考虑一下"
    quote_hint = f"听到您说「{customer_quote.strip()[:28]}」，" if (customer_quote or "").strip() else ""

    mapping = {
        "太贵了": (
            f"{quote_hint}完全理解您的顾虑，花钱确实要看值不值、压力大不大。",
            f"「{name}」是{price}元，重点覆盖{feat}。如果只看总价会觉得有门槛，但分摊下来其实是为了避免大额支出风险，我们可以按您的预算先看基础版或拆解性价比。",
            "您现在更倾向于把预算控制在多少以内？我帮您按这个预算筛两个更轻松的方案对比一下。",
        ),
        "再考虑一下": (
            f"{quote_hint}没关系，做决定前多花点时间衡量是非常稳妥的做法。",
            f"我把「{name}」（{price}元）的核心亮点{feat}整理成一页对比清单发您，省得您自己翻条款。",
            "方便问一下您目前最纠结的是价格、保障范围还是其他哪一点？我提前帮您把疑问核清楚。",
        ),
        "问问家人": (
            f"{quote_hint}这种家庭决策和家人一起商量非常合理，也更安心。",
            f"很多客户也是先和家里人沟通。我可以帮您准备一份「{name}」（{price}元）的三要点摘要，把{feat}和适用条件列清楚，您拿去跟家人聊更省事。",
            "家人一般最关心费用还是保障责任？我把他们可能问的点一并附在里面。",
        ),
        "已有同类产品": (
            f"{quote_hint}您已经提前做好配置了，说明规划意识很强！",
            f"并不一定需要重复买，我们可以看看现有方案和「{name}」（{price}元）在{feat}上有没有互补空间，或者保额/体验是不是还有提升余地。",
            "您方便说下现有产品大概覆盖什么内容吗？我帮您做个查漏补缺，合适再看。",
        ),
        "担心售后理赔": (
            f"{quote_hint}您把后续服务和理赔放在第一位，这点特别专业，也是最该关心的。",
            f"「{name}」（{price}元）所有责任、等待期和免责条件都写在正式合同里，符合条款约定即可按流程线上提交资料跟进。",
            "我把最常见的理赔流程和注意事项发您看一遍，有不清楚的条款我逐条给您解释。",
        ),
    }
    emp, res, adv = mapping.get(tag, mapping["再考虑一下"])
    return {"objectionTag": tag, "empathy": emp, "resolve": res, "advance": adv}

def _build_red_black(industry, scene, objection_tag):
    """红黑榜反面对比（#14）。"""
    if scene == "objection" or objection_tag == "太贵了":
        return [
            {"bad": "这已经是最划算的了，再便宜肯定没这个好。",
             "good": "理解您关注预算，我们可以按您舒服的支出区间对比基础款和进阶款。",
             "reason": "避免极限词和否定客户感受，先共情再给选择。"},
            {"bad": "现在不买以后涨价，绝对会后悔。",
             "good": "您可以先留一份对比资料慢慢看，确定适合后再办理也不迟。",
             "reason": "避免焦虑营销和绝对化表述，降低抵触。"},
        ]
    if industry == "insurance":
        return [
            {"bad": "这款肯定能赔，百分百保本保息。",
             "good": "具体保障责任与给付条件以条款约定为准，符合条件即可按流程申请。",
             "reason": "保险严禁绝对化理赔承诺与保本保息表述。"},
            {"bad": "你现在买就对了，别问那么多。",
             "good": "我先帮您把保障范围、免责条件和费用拆开讲清楚，您核对觉得合适再决定。",
             "reason": "透明讲解更能建立信任并减少后续退保投诉。"},
        ]
    return [
        {"bad": "永久免费、零风险，绝对全网最低。",
         "good": "当前活动规则下可享对应优惠，具体权益与有效期以页面说明为准。",
         "reason": "避免极限词与虚假承诺，防止客诉与违规。"},
        {"bad": "要不要？不要就算了。",
         "good": "这款在同价位口碑不错，您更看重性价比还是升级体验？我再帮您筛一下。",
         "reason": "封闭式收口容易终结对话，换成轻提问更容易接话。"},
    ]

def _build_follow_ups(industry, prod, scene, objection_tag, compare_prod):
    """客户追问预测 + 二轮接招话术（#15）。"""
    price = _prod_price(prod)
    name = prod["name"]
    feat = (prod.get("features") or ["核心权益"])[0]
    if compare_prod:
        cp_name = compare_prod["name"]
        cp_price = _prod_price(compare_prod)
        return [
            {"question": f"「{name}」和「{cp_name}」到底哪个更值？",
             "intent": "决策摇摆",
             "reply": f"两款定位不同：预算优先、想先轻装上阵可选价格更低的那款；更看重核心权益（如{feat}）且预算匹配，选「{name}」（{price}元）或「{cp_name}」（{cp_price}元）更合适。您更看重哪一项？"},
            {"question": "如果先选便宜的，以后还能升级/换吗？",
             "intent": "怕买错",
             "reply": "是否支持调整或补充需看具体规则，一般建议先把最核心需求覆盖到位，后续有变化再做补充搭配，这样最稳妥。"},
            {"question": "两款的限制条件有什么差别？",
             "intent": "审慎核实",
             "reply": f"除了价格（{price}元 vs {cp_price}元），两款在具体条款、适用范围上有差异，我可以把关键差异标红发您逐项对比。"},
        ]
    if scene == "objection":
        return [
            {"question": "有没有更便宜、门槛更低的替代款？",
             "intent": "预算压价",
             "reply": f"有的，我们可以先看低一档的基础款把核心需求保住，后续预算宽裕再补齐，这样当下压力会小很多。"},
            {"question": "我发给家人看完，怎么快速讲清楚重点？",
             "intent": "转述困难",
             "reply": f"您只要记住三句话就行：叫「{name}」、费用{price}元、核心亮点是{feat}。我也可以帮您整理一段简短卡片方便直接转发。"},
            {"question": "到时候真要用的时候，流程麻烦吗？",
             "intent": "售后担忧",
             "reply": "一般按页面/合同提示线上提交基础资料即可，我也会把注意事项提前发给您，遇到问题随时找我协助跟进。"},
        ]
    if industry == "insurance":
        return [
            {"question": "等待期多久？哪些情况不赔？",
             "intent": "核查免责",
             "reply": f"「{name}」的等待期与责任免除都以正式合同条款为准，我可以把关键条款高亮标出来发您，提前看清楚最安心。"},
            {"question": f"年缴{price}元，缴费期满后还有保障吗？",
             "intent": "期限疑问",
             "reply": f"保障期限为「{prod.get('term', '以合同为准')}」，交费期和保障期是两个概念，具体以计划书和合同约定为准，我给您拉一份时间轴一看就懂。"},
            {"question": "现在买和明年买有啥区别？",
             "intent": "拖延决策",
             "reply": "一般年龄和健康状况变化会影响投保条件与费用测算，您可以先核对当前是否符合投保要求，了解清楚再决定节奏。"},
        ]
    if industry == "telecom":
        return [
            {"question": "有合约期吗？中途想换套餐或取消怎么办？",
             "intent": "合约顾虑",
             "reply": f"「{name}」（月租{price}元）的合约期与违约规则均以业务办理单为准，办理前我会逐项和您确认清楚，您安心再决定。"},
            {"question": "我是老用户/外网号码，能直接转或者携号转网吗？",
             "intent": "办理资格",
             "reply": "是否支持直接变更或携号转网需结合您当前号码的合约状态核验，您告诉我大概情况，我帮您查一下最快办理方式。"},
            {"question": "宽带安装要等多久？副卡和流量怎么共享？",
             "intent": "使用细节",
             "reply": f"这款含{prod.get('broadband', 0)}M宽带、{prod.get('data', 0)}G流量及副卡共享权益，安装时效按所在小区资源安排，通常确认后可预约上门。"},
        ]
    return [
        {"question": "现在下单有什么优惠或赠品？",
         "intent": "追问促销",
         "reply": f"「{name}」（{price}元）当前权益以活动页实时规则为准，我帮您把目前能叠加的优惠列一下，您看哪个更划算。"},
        {"question": "质量/售后有保障吗？不合适能退换吗？",
         "intent": "售后顾虑",
         "reply": "商品支持按平台规则办理售后与退换，具体时效和条件我发您说明卡片，您放心选。"},
        {"question": "和市面上同类比，亮点到底在哪？",
         "intent": "竞品对比",
         "reply": f"这款最突出的是「{feat}」，同价位里口碑比较稳，很多客户复购也是因为这点。您最在意哪一项体验？"},
    ]

def predict_next_followups(industry, prod, current_text, last_question="", last_intent="",
                           round_num=2, compare_prod=None, persona=None):
    """基于上一轮选中的追问与当前编辑框话术，自动推演下一轮客户追问与接招话术。"""
    persona = persona or store.DEFAULT_SCRIPT_PERSONA
    price = _prod_price(prod)
    name = prod["name"]
    feat = (prod.get("features") or ["核心权益"])[0]
    ind_label = INDUSTRIES.get(industry, {"label": "销售"})["label"]
    round_num = max(2, int(round_num or 2))

    # ---- LLM 路径 ----
    if llm.llm_configured():
        resp = llm.chat_json([
            {"role": "system", "content":
                f"你是{ind_label}资深销售教练。销售刚刚发出了针对上一轮追问的回复，"
                f"请预测客户在第 {round_num} 轮最可能继续提出的 3 个新追问（不要重复上一轮问题），"
                "并为每个追问给出合规、自然、可发送的接招话术。"},
            {"role": "user", "content":
                f"产品：{name}（{price}元，卖点：{feat}）\n"
                f"上一轮追问（意图：{last_intent or '未知'}）：{last_question or '无'}\n"
                f"销售当前准备发出的回复：{current_text}\n"
                '输出 JSON：{"followUps":[{"question":"...","intent":"...","reply":"..."}]}'},
        ])
        if resp and isinstance(resp.get("followUps"), list) and resp["followUps"]:
            fus = []
            for f in resp["followUps"][:3]:
                if f.get("question") and f.get("reply"):
                    fus.append({
                        "question": str(f["question"]).strip(),
                        "intent": str(f.get("intent") or "深入追问").strip(),
                        "reply": _apply_persona(str(f["reply"]).strip(), persona, include_signature=False),
                    })
            if fus:
                return {"round": round_num, "context": last_intent or "深入追问",
                        "followUps": fus, "engine": "llm"}

    # ---- 模板推演路径：按行业 + 上轮意图/关键词 + 轮次生成不重复的下一轮追问 ----
    sig_text = f"{last_intent} {last_question} {current_text}"
    if round_num >= 3:
        if industry == "insurance":
            raw = [
                {"question": "办理时需要准备哪些材料？健康告知怎么填？",
                 "intent": "准备办理",
                 "reply": "一般准备身份证和常用银行卡信息即可，健康告知按实际情况如实填写，有不确定的项我陪您逐条核对。"},
                {"question": "签完合同后不合适，还有反悔期吗？",
                 "intent": "最后安心",
                 "reply": "具体犹豫期天数与规则以正式合同条款为准，期间您可以安心再核查一遍条款细节。"},
                {"question": "保单生效后去哪里查？后续谁来跟进？",
                 "intent": "后续服务",
                 "reply": "生效后可在官方渠道随时查询电子保单，后续理赔或信息变更您也可以直接联系我协助跟进。"},
            ]
        elif industry == "telecom":
            raw = [
                {"question": "今天确认的话，什么时候生效？下个月怎么扣费？",
                 "intent": "生效时间",
                 "reply": "具体生效时间与计费规则以办理确认单为准，办理完成后会收到官方短信提醒，账单透明可查。"},
                {"question": "需要带本人证件去营业厅吗？能线上办完吗？",
                 "intent": "办理方式",
                 "reply": "按当前业务类型提示核验身份即可办理，我把所需材料和入口发您，省得您多跑一趟。"},
                {"question": "办完后流量超了会怎么算？",
                 "intent": "资费确认",
                 "reply": "套餐外资费标准均在办理单明码标价，也可以开通流量提醒，避免产生意外费用。"},
            ]
        else:
            raw = [
                {"question": "大概多久能发货/送到？",
                 "intent": "物流时效",
                 "reply": "预计时效以订单页实时显示为准，发出后您可以在物流详情里随时查看进度。"},
                {"question": "现在拍下能开发票或走企业报销吗？",
                 "intent": "票据确认",
                 "reply": "支持按平台规则申请对应电子发票，您下单时勾选或完成后随时在订单里补开就行。"},
                {"question": "收到后如果有问题，直接找您处理吗？",
                 "intent": "售后保障",
                 "reply": "是的，您收到后有任何疑问随时发我，我会协助您对接售后流程快速处理。"},
            ]
    elif any(k in sig_text for k in ("优惠", "促销", "赠品", "折扣", "划算")):
        raw = [
            {"question": "这个优惠什么时候截止？名额还多吗？",
             "intent": "确认时效",
             "reply": f"当前活动周期和规则以页面实时展示为准，如果您对「{name}」比较满意，我可以先帮您核对今天能享受到的具体权益。"},
            {"question": "这些权益是长期有效，还是只有首月/首期？",
             "intent": "核查限制",
             "reply": "各权益的有效期与续享规则都会在说明页标注清楚，我给您逐条截出来核对，避免理解偏差。"},
            {"question": "如果现在确认办理，下一步怎么操作？",
             "intent": "办理流程",
             "reply": "流程很简单，您核对好费用和核心条款后，我发您正式办理指引，几分钟就能完成确认。"},
        ]
    elif any(k in sig_text for k in ("合约", "期限", "违约", "交费期", "缴费期", "到期")):
        raw = [
            {"question": "到期后是自动续还是需要重新确认？",
             "intent": "续期规则",
             "reply": "是否自动续约/续保均以合同或业务单约定为准，到期前也会有通知提醒，您可以提前决定。"},
            {"question": "如果中间情况变了，能灵活调整吗？",
             "intent": "灵活性",
             "reply": "不同产品的变更规则有差异，我可以帮您把可调整的范围和注意事项提前列清楚，您心里更有底。"},
            {"question": "按这个价格，跟基础款比多出来的钱值在哪？",
             "intent": "价值核对",
             "reply": f"「{name}」（{price}元）主要升级在「{feat}」，您可以看自己平常用不用得上，用得上就很值。"},
        ]
    elif any(k in sig_text for k in ("售后", "理赔", "退换", "等待期", "免责", "流程")):
        raw = [
            {"question": "具体大概要多久能处理完？",
             "intent": "时效确认",
             "reply": "正常材料齐全的情况下会按条款/平台标准时效推进，我也会同步帮您留意进度节点。"},
            {"question": "有没有什么容易忽略的限制或雷区？",
             "intent": "避坑核实",
             "reply": "我把最容易被忽略的 2-3 条注意事项整理成清单发您，确认前看一眼最稳妥。"},
            {"question": "明白流程了，那现在选哪一档最适合我？",
             "intent": "临门选型",
             "reply": f"结合前面沟通的需求，「{name}」（{price}元）在{feat}上最贴合，您可以先核对确认。"},
        ]
    elif any(k in sig_text for k in ("对比", "竞品", "亮点", "哪个更值", "区别")):
        raw = [
            {"question": "听起来不错，那它的短板或者不适合谁？",
             "intent": "客观审视",
             "reply": f"实话实说，如果您更追求极低门槛而不是「{feat}」，那它未必是最省钱的；但看重综合体验的话确实很均衡。"},
            {"question": "你们老客户里，多数人最后选了哪一款？",
             "intent": "从众参考",
             "reply": f"预算匹配且在意「{feat}」的客户，选择「{name}」（{price}元）的比例比较高；具体还是要看您的实际需求。"},
            {"question": "我拿去对比完再定，方便发我一份对比表吗？",
             "intent": "资料留存",
             "reply": "没问题，我这就整理好一页对比要点发您，您慢慢看，有疑问随时叫我。"},
        ]
    else:
        raw = [
            {"question": "除了价格，还有没有隐藏费用？",
             "intent": "费用透明",
             "reply": f"「{name}」标注的费用是{price}元，其余涉及的可选服务或规则都会在确认前明示，不会有隐性收费。"},
            {"question": "大概什么时候办最合适？",
             "intent": "决策节奏",
             "reply": "您可以根据自己当前需求紧急程度决定，先把关键条款和适用条件核清楚，觉得合适再办理就行。"},
            {"question": "如果我要现在确认，具体怎么开始？",
             "intent": "办理指引",
             "reply": "我发您一份简明办理步骤，您按提示核对信息即可，过程中卡在哪里随时发我。"},
        ]

    for f in raw:
        f["reply"] = _apply_persona(f["reply"], persona, include_signature=False)
    return {"round": round_num, "context": last_intent or "深入追问",
            "followUps": raw, "engine": "template"}

def _build_template_versions(industry, prod, level, scene, tags, objection_tag, customer_quote, compare_prod, persona):
    """生成 3 套风格版本（专业数据版 / 亲切口语版 / 极简直给版）及附加结构。"""
    price = _prod_price(prod)
    name = prod["name"]
    desc = prod.get("desc", "")
    feats = prod.get("features") or []
    feat_str = "、".join(feats[:2]) or "核心卖点"
    concern = _concern_label(industry, tags)
    comparison = _build_comparison(industry, prod, compare_prod) if compare_prod else None
    obj_struct = _build_objection_structure(industry, prod, objection_tag, customer_quote) if scene == "objection" else None

    if comparison:
        cp_name = compare_prod["name"]
        cp_price = _prod_price(compare_prod)
        pro_txt = (f"您好！为您做一下「{name}」（{price}元）和「{cp_name}」（{cp_price}元）的客观对比："
                   f"「{name}」突出{feat_str}；「{cp_name}」侧重{'、'.join((compare_prod.get('features') or [])[:2]) or '基础实用'}。"
                   f"{comparison['advice']}您看更偏好哪一类？")
        emp_txt = (f"您好！这两款确实挺多人纠结的，其实很好选——"
                   f"如果您想把{concern}照顾得更周全，可以优先看「{name}」（{price}元）；要是想先控制预算轻松起步，「{cp_name}」（{cp_price}元）也很实在。"
                   f"您告诉我最在意哪一点，我直接帮您拍板对比。")
        con_txt = (f"两款快速对比：「{name}」{price}元（{feat_str}）；「{cp_name}」{cp_price}元。"
                   f"预算优先选便宜的，看重配置选前者。您倾向哪款？")
    elif obj_struct:
        pro_txt = f"{obj_struct['empathy']}{obj_struct['resolve']}{obj_struct['advance']}"
        emp_txt = f"理解您！{obj_struct['empathy']}其实换个角度看，{obj_struct['resolve']}{obj_struct['advance']}"
        con_txt = f"理解您的顾虑。关于「{name}」（{price}元），核心是{feat_str}。{obj_struct['advance']}"
    elif scene == "icebreak":
        pro_txt = (f"您好！了解到您近期在关注{concern}，我先发您一款匹配度高的「{name}」（{price}元，{feat_str}）供参考。"
                   f"您目前最优先想解决哪一类需求？")
        emp_txt = (f"您好呀，平时大家聊到{concern}都会有点头疼。刚整理了「{name}」的简明资料（{price}元），"
                   f"亮点是{feat_str}，您抽空看看有没有感兴趣的点？")
        con_txt = f"您好！看到您关注{concern}，推荐了解「{name}」（{price}元，{feat_str}）。方便聊下您的预算范围吗？"
    elif scene == "discovery":
        pro_txt = (f"您好！为了帮您更精准匹配类似「{name}」（{price}元）的方案，想先确认两个信息："
                   f"一是您对{concern}最看重哪项指标，二是大致预算区间。我按这两个条件帮您筛选对比。")
        emp_txt = (f"您好！每个人情况不一样，买对不买贵最重要。您平时最担心{concern}哪块问题？"
                   f"说个大概想法就行，我拿「{name}」（{price}元）这类方案给您做参考。")
        con_txt = f"您好！推荐前想先确认两件事：1.您最关注{concern}哪点？2.预算大概多少？我帮您精准配。"
    elif scene == "closing":
        pro_txt = (f"您好！综合您看重的{concern}，「{name}」（{price}元）在{feat_str}上都比较匹配。"
                   f"如果您核对条款与说明没问题，我现在可以协助您完成后续办理步骤，您看现在方便确认吗？")
        emp_txt = (f"您好！您前面提到的{concern}，其实「{name}」（{price}元）正好能贴合。"
                   f"要是觉得方案合适，我可以一步步陪您办完，省得您自己折腾；还有哪里拿不准的随时问我。")
        con_txt = f"「{name}」（{price}元，{feat_str}）和您的需求很贴合。如果没其他疑问，需要我发您办理指引吗？"
    elif scene == "followup":
        pro_txt = (f"您好！之前沟通的「{name}」（{price}元）我这边一直帮您留着资料，目前核心亮点仍是{feat_str}。"
                   f"不知道您近期对{concern}的计划有没有更新？有需要我随时补充对比。")
        emp_txt = (f"您好呀，好久没跟您联系啦！想到之前您看过「{name}」（{price}元），最近刚好整理了新的要点说明，"
                   f"顺手发您备着，不打扰您决策，有疑问随时喊我。")
        con_txt = f"您好，回访下之前看的「{name}」（{price}元）。近期还有{concern}的需求吗？需要新版说明随时说。"
    else:
        tpl = SCRIPTS[industry].get(level, SCRIPTS[industry][2])
        pro_txt = tpl.format(price=price, name=name, desc=desc, feature=feat_str, concern=concern)
        emp_txt = (f"您好！聊到{concern}，我挺建议您看看「{name}」，{price}元就能覆盖{feat_str}。"
                   f"很多需求相似的客户也是先从这款了解起的，您可以先看看细节，合适再考虑。")
        con_txt = f"推荐「{name}」：{price}元，核心亮点{feat_str}。贴合{concern}需求，需要发您详细对比吗？"

    versions = [
        {"style": "professional", "label": "专业数据版", "text": _apply_persona(pro_txt, persona)},
        {"style": "empathy", "label": "亲切口语版", "text": _apply_persona(emp_txt, persona)},
        {"style": "concise", "label": "极简直给版", "text": _apply_persona(con_txt, persona)},
    ]
    for v in versions:
        v["checks"] = check_script_compliance(v["text"], prod, compare_prod)
    return versions, comparison, obj_struct

def generate_script(industry, prod, level, scene, tags,
                    objection_tag="", customer_quote="", compare_prod=None, persona=None):
    """话术生成：LLM 优先，未配置/失败降级模板，返回多风格版本、对比表、异议拆解、红黑榜、追问预测。"""
    scene = scene if scene in SCRIPT_SCENES else "pitch"
    persona = persona or store.DEFAULT_SCRIPT_PERSONA
    price = _prod_price(prod)
    checks_common = dict(editable=True, aiGenerated=True, sceneType=scene, sceneLabel=SCRIPT_SCENES[scene])

    # 先构建模板兜底结构，保证 LLM 返回缺字段时可无缝补齐
    tpl_versions, comparison, obj_struct = _build_template_versions(
        industry, prod, level, scene, tags, objection_tag, customer_quote, compare_prod, persona)
    tpl_red_black = _build_red_black(industry, scene, objection_tag)
    tpl_follow_ups = _build_follow_ups(industry, prod, scene, objection_tag, compare_prod)
    for fu in tpl_follow_ups:
        fu["reply"] = _apply_persona(fu["reply"], persona, include_signature=False)
    persona_applied = _describe_persona_applied(persona)
    tpl_key_points = [f"{prod['name']}：{price}元"] + [f for f in (prod.get("features") or [])[:3]]
    if compare_prod:
        tpl_key_points.append(f"对比：{compare_prod['name']}（{_prod_price(compare_prod)}元）")

    # ---- LLM 路径 ----
    if llm.llm_configured():
        rules = llm.get_rules_text("script")
        detail = prod.get("detail") or {}
        persona_desc = (f"称呼习惯：{persona.get('salutation') or '您好'}；"
                        f"表情风格：{'可点缀1个emoji' if persona.get('emojiStyle') == 'light' else '不使用emoji'}；"
                        f"署名：{persona.get('signature') or '无'}；"
                        f"个人口癖：{persona.get('toneNote') or '自然专业'}。")
        extra = ""
        if scene == "objection":
            extra += f"\n当前为异议攻坚场景，客户抗性类型：{objection_tag or '通用异议'}，客户原话：{customer_quote or '无'}。"
        if compare_prod:
            extra += f"\n请将主推产品与对比产品对比：{json.dumps({k: compare_prod.get(k) for k in compare_prod if k not in ('detail','attrs')}, ensure_ascii=False)}"
        resp = llm.chat_json([
            {"role": "system", "content":
                f"你是{INDUSTRIES[industry]['label']}的资深销售话术专家。严格遵循以下规则：\n{rules}\n"
                f"沟通场景：{SCRIPT_SCENES[scene]}。推荐等级：{level}（1强推荐/2推荐/3可选）。"
                f"客户画像标签：{'、'.join(tags) or '未知'}。\n个人风格名片：{persona_desc}{extra}"},
            {"role": "user", "content":
                f"主推产品数据（数字只能引用真实字段）：{json.dumps({k: prod.get(k) for k in prod if k not in ('detail','attrs')}, ensure_ascii=False)}\n"
                f"产品详情：{json.dumps(detail, ensure_ascii=False)[:700]}\n"
                "请输出 JSON："
                '{"versions":['
                '{"style":"professional","label":"专业数据版","text":"..."},'
                '{"style":"empathy","label":"亲切口语版","text":"..."},'
                '{"style":"concise","label":"极简直给版","text":"..."}],'
                '"keyPoints":["要点1","要点2","要点3"],'
                '"objectionStructure":{"empathy":"共情缓冲","resolve":"拆解化解","advance":"轻推进"},'
                '"redBlackList":[{"bad":"反面示例","good":"推荐说法","reason":"原因"}],'
                '"followUps":[{"question":"客户可能追问","intent":"意图","reply":"二轮接招话术"}]}'},
        ])
        if resp and (resp.get("versions") or resp.get("text")):
            raw_versions = resp.get("versions")
            if isinstance(raw_versions, list) and raw_versions:
                versions = []
                for idx, v in enumerate(raw_versions[:3]):
                    txt = (v.get("text") or "").strip()
                    if not txt:
                        continue
                    label = v.get("label") or ["专业数据版", "亲切口语版", "极简直给版"][idx]
                    style = v.get("style") or ["professional", "empathy", "concise"][idx]
                    sig = (persona.get("signature") or "").strip()
                    if sig and sig not in txt:
                        txt = txt.rstrip() + f"\n—— {sig}"
                    versions.append({"style": style, "label": label, "text": txt,
                                     "checks": check_script_compliance(txt, prod, compare_prod)})
            else:
                txt = (resp.get("text") or "").strip()
                versions = [{"style": "professional", "label": "专业数据版", "text": txt,
                             "checks": check_script_compliance(txt, prod, compare_prod)}] + tpl_versions[1:]
            if versions:
                obj_out = resp.get("objectionStructure") if scene == "objection" and isinstance(resp.get("objectionStructure"), dict) else obj_struct
                rb_out = resp.get("redBlackList") if isinstance(resp.get("redBlackList"), list) and resp.get("redBlackList") else tpl_red_black
                fu_out = resp.get("followUps") if isinstance(resp.get("followUps"), list) and resp.get("followUps") else tpl_follow_ups
                return {
                    **checks_common,
                    "text": versions[0]["text"],
                    "keyPoints": resp.get("keyPoints") or tpl_key_points,
                    "versions": versions,
                    "comparison": comparison,
                    "objectionStructure": obj_out,
                    "redBlackList": rb_out[:3],
                    "followUps": fu_out[:3],
                    "persona": persona,
                    "personaApplied": persona_applied,
                    "engine": "llm",
                    "checks": versions[0]["checks"],
                }

    # ---- 模板降级路径 ----
    return {
        **checks_common,
        "text": tpl_versions[0]["text"],
        "keyPoints": tpl_key_points,
        "versions": tpl_versions,
        "comparison": comparison,
        "objectionStructure": obj_struct,
        "redBlackList": tpl_red_black,
        "followUps": tpl_follow_ups,
        "persona": persona,
        "personaApplied": persona_applied,
        "engine": "template",
        "checks": tpl_versions[0]["checks"],
    }

# ================================================================ 虚拟IP导购对话引擎
CN_NUM = {"零": 0, "一": 1, "二": 2, "两": 2, "三": 3, "四": 4, "五": 5, "六": 6, "七": 7, "八": 8, "九": 9}

def parse_budget(text):
    """解析预算：五百→500、三千→3000、一百三→130、一万五→15000、预算128→128。
    中文数字优先；纯数字提取前剔除 30G/35岁/300M 等带单位数字。"""
    m = re.search(r"([零一二两三四五六七八九])万([一二两三四五六七八九]?)", text)
    if m:
        v = CN_NUM[m.group(1)] * 10000
        if m.group(2):
            v += CN_NUM[m.group(2)] * 1000
        return v
    m = re.search(r"([零一二两三四五六七八九])千", text)
    if m:
        return CN_NUM[m.group(1)] * 1000
    m = re.search(r"([零一二两三四五六七八九])百([一二两三四五六七八九]?)", text)
    if m:
        v = CN_NUM[m.group(1)] * 100
        if m.group(2):
            v += CN_NUM[m.group(2)] * 10
        return v
    m = re.search(r"([零一二两三四五六七八九])十", text)
    if m:
        return CN_NUM[m.group(1)] * 10
    cleaned = re.sub(r"\d+(\.\d+)?\s*(万|千|[GgMmBb]|岁|年|代)", " ", text)
    m = re.search(r"(\d{2,5})", cleaned)
    if m and any(k in text for k in ("预算", "块", "元", "左右", "以内", "不超过")):
        return int(m.group(1))
    return None

def parse_age(text):
    m = re.search(r"(\d{1,2})\s*岁", text)
    return int(m.group(1)) if m else None

def guide_chat(text, industry):
    """3D虚拟IP导购员大脑：语音/文本输入 → 意图+槽位 → 推荐+追问 → 驱动虚拟形象。"""
    t = text.lower()
    slots, followups = {}, []
    intent = "咨询"

    if industry == "insurance":
        type_map = {"重疾": "重疾险", "癌症": "重疾险", "大病": "重疾险", "医疗": "医疗险",
                    "住院": "医疗险", "百万医疗": "医疗险", "意外": "意外险", "磕碰": "意外险",
                    "教育金": "教育金", "上大学": "教育金", "上学": "教育金",
                    "养老": "养老年金", "退休": "养老年金", "寿险": "寿险", "身故": "寿险"}
        for k, v in type_map.items():
            if k in t:
                slots["type"] = v
                break
        age = parse_age(text)
        if age:
            slots["age"] = age
        budget = parse_budget(text)
        if budget:
            slots["budget"] = budget
        if re.search(r"想买|需要|配置|规划|推荐|投保", t):
            intent = "购买意向"
        if slots.get("type"):
            followups.append(f"请问被保险人今年多大年纪？（影响承保范围）" if "age" not in slots else "")
        if "age" in slots and "coverage" not in slots and slots.get("type") in ("重疾险", "医疗险", "意外险", "寿险"):
            followups.append("您希望保额大概多少万？（如30万、50万）")
        if "budget" not in slots:
            followups.append("您每年缴费的预算大概是多少？")
        tags = [v for v in ("重疾", "医疗", "意外", "教育", "养老") if v in t]

    elif industry == "mall":
        recv_map = {"爸妈": "父母", "父母": "父母", "老人": "父母", "妈妈": "父母", "爸爸": "父母",
                    "孩子": "儿童", "儿童": "儿童", "宝宝": "儿童", "侄子": "儿童",
                    "老婆": "爱人", "爱人": "爱人", "老公": "爱人", "女朋友": "爱人", "男朋友": "爱人",
                    "朋友": "朋友", "同事": "朋友"}
        for k, v in recv_map.items():
            if k in t:
                slots["forWho"] = v
                break
        cat_map = {"保温杯": "数码家电", "耳机": "数码家电", "手环": "数码家电", "数码": "数码家电",
                   "围巾": "服饰家居", "衣服": "服饰家居", "积木": "母婴玩具", "玩具": "母婴玩具",
                   "护肤": "美妆个护", "化妆品": "美妆个护", "按摩": "健康电器", "破壁机": "厨房电器",
                   "厨房": "厨房电器"}
        for k, v in cat_map.items():
            if k in t:
                slots["category"] = v
                break
        budget = parse_budget(text)
        if budget:
            slots["budget"] = budget
        if re.search(r"想买|要买|推荐|送|礼物|入手|下单", t):
            intent = "购买意向"
        if "budget" not in slots:
            followups.append("您的预算大概是多少？")
        if "forWho" not in slots and re.search(r"送|礼物", t):
            followups.append("请问是送给谁呢？父母、孩子还是朋友？")
        tags = list(recv_map.values())[:1] if slots.get("forWho") else []

    else:  # telecom
        budget = parse_budget(text)
        if budget:
            slots["budget"] = budget
        m = re.search(r"(\d+)\s*[gG]", t)
        if m:
            slots["data"] = int(m.group(1))
        if re.search(r"宽带|WiFi|wifi", t):
            slots["broadband"] = 300
        if re.search(r"副卡|两个人|家人|共享", t):
            slots["terminals"] = 2
        if re.search(r"想换|新办|办理|办理套餐", t):
            intent = "购买意向"
        tags = ["流量", "宽带"] if slots else []

    fields = [{"code": k, "value": v} for k, v in slots.items()]
    recs = recommend(industry, fields, 3)

    # 导购员回复话术（虚拟IP口吻）
    label = INDUSTRIES[industry]["label"]
    if recs:
        top = recs[0]
        slot_cn = {"budget": "预算", "type": "险种", "age": "年龄", "coverage": "保额",
                   "category": "品类", "forWho": "送礼对象", "data": "流量", "broadband": "宽带",
                   "terminals": "副卡"}
        slot_txt = "、".join(f"{slot_cn.get(k, k)}{v}" for k, v in slots.items()) or "需求"
        reply = f"好的，明白了！结合您说的{slot_txt}，"
        reply += f"我最推荐的是「{top['name']}」，{top['reason']}。"
        if len(recs) > 1:
            reply += f"另外还有「{recs[1]['name']}」也很合适，您可以对比看看。"
    else:
        reply = f"抱歉，暂时没有完全匹配的商品，我帮您放宽一点条件再看，或您告诉我更具体的需求。"
    if followups:
        reply += " " + followups[0]

    return {
        "intent": intent, "slots": slots, "tags": tags,
        "recommendations": [{"productId": r["productId"], "name": r["name"], "price": r["price"],
                             "level": r["level"], "reason": r["reason"]} for r in recs],
        "reply": reply, "followup": followups[0] if followups else "",
        "aiGenerated": True,
    }

# ================================================================ 语音识别（vosk 开源替代，可换讯飞 ASR）
MODEL_DIR = BASE / "models" / "vosk-model-small-cn-0.22"
_asr_model = None

def get_asr_model():
    global _asr_model
    if _asr_model is None:
        if not MODEL_DIR.exists():
            return None
        from vosk import Model
        _asr_model = Model(str(MODEL_DIR))
    return _asr_model

@app.post("/api/v1/asr/recognize")
def api_asr():
    """音频(WAV/16k)上传 → 转写文本。替换讯飞ASR时仅需替换本实现。"""
    f = request.files.get("audio")
    if not f:
        return err(400, "参数校验失败", {"audio": "必填音频文件"})
    model = get_asr_model()
    if model is None:
        return err(504, "语音识别模型未就绪", "请先下载 vosk 中文模型到 smart_marketing/models/")
    import io
    from vosk import KaldiRecognizer
    try:
        wf = wave.open(io.BytesIO(f.read()), "rb")
        rec = KaldiRecognizer(model, wf.getframerate())
        rec.SetWords(False)
        results = []
        while True:
            data = wf.readframes(4000)
            if len(data) == 0:
                break
            if rec.AcceptWaveform(data):
                results.append(json.loads(rec.Result()).get("text", ""))
        results.append(json.loads(rec.FinalResult()).get("text", ""))
        text = "".join(results)
        return ok({"text": text, "duration": int(wf.getnframes() / wf.getframerate()),
                   "engine": "vosk-open-source", "provider": "本地开源(可替换讯飞ASR)"})
    except Exception as e:
        return err(400, f"音频解析失败: {e}")

# ================================================================ 公共业务接口
@app.get("/api/v1/industries")
def api_industries():
    return ok({"list": [{"code": k, "label": v["label"],
                         "count": len(get_products(k))} for k, v in INDUSTRIES.items()]})

@app.get("/api/v1/products")
def api_products():
    ind = request.args.get("industry", "insurance")
    if ind not in INDUSTRIES:
        return err(404, "资源不存在")
    return ok({"industry": ind, "label": INDUSTRIES[ind]["label"],
               "list": get_products(ind)})

@app.post("/api/v1/recommend/packages")
def api_recommend():
    """产品推荐：三角色可用（消费者主入口）。"""
    t0 = time.time()
    body = request.get_json(silent=True) or {}
    industry = body.get("industry", "insurance")
    if industry not in INDUSTRIES:
        return err(400, "参数校验失败", {"industry": "须为 insurance/mall/telecom"})
    fields = body.get("fields")
    if not fields or not isinstance(fields, list):
        return err(400, "参数校验失败", {"fields": "必填且为数组"})
    top_n = body.get("topN", 5)
    if not isinstance(top_n, int) or not 1 <= top_n <= 20:
        return err(400, "参数校验失败", {"topN": "1-20"})
    lst = recommend(industry, fields, top_n)
    return ok({"industry": industry, "list": lst, "cost": int((time.time() - t0) * 1000)})

@app.post("/api/v1/script/generate")
def api_script_generate():
    """话术生成：销售/管理员可用。支持场景、异议攻坚、双产品对比、多风格、个人风格名片、红黑榜与追问预测。"""
    info, denial = current_user(["sales", "admin"])
    if denial: return denial
    body = request.get_json(silent=True) or {}
    industry = body.get("industry", "insurance")
    pid = body.get("productId")
    if industry not in INDUSTRIES:
        return err(400, "参数校验失败", {"industry": "无效"})
    prod = find_product(industry, pid)
    if not prod:
        return err(404, "资源不存在")
    compare_pid = (body.get("compareProductId") or "").strip()
    compare_prod = None
    if compare_pid and compare_pid != pid:
        compare_prod = find_product(industry, compare_pid)
    persona = store.get_script_persona(info["username"])
    if isinstance(body.get("persona"), dict):
        persona = {**persona, **{k: v for k, v in body["persona"].items() if k in store.DEFAULT_SCRIPT_PERSONA}}
    result = generate_script(
        industry, prod, body.get("level", 2),
        body.get("sceneType", "pitch"),
        body.get("profileTags", []),
        objection_tag=(body.get("objectionTag") or "").strip(),
        customer_quote=(body.get("customerQuote") or "").strip(),
        compare_prod=compare_prod,
        persona=persona,
    )
    return ok(result)

@app.get("/api/v1/script/persona")
def api_script_persona_get():
    info, denial = current_user(["sales", "admin"])
    if denial: return denial
    return ok(store.get_script_persona(info["username"]))

@app.put("/api/v1/script/persona")
def api_script_persona_put():
    info, denial = current_user(["sales", "admin"])
    if denial: return denial
    body = request.get_json(silent=True) or {}
    saved = store.save_script_persona(info["username"], body)
    return ok(saved)

@app.post("/api/v1/script/check")
def api_script_check():
    """话术编辑后实时合规校验。"""
    info, denial = current_user(["sales", "admin"])
    if denial: return denial
    body = request.get_json(silent=True) or {}
    industry = body.get("industry", "insurance")
    pid = body.get("productId")
    cpid = (body.get("compareProductId") or "").strip()
    prod = find_product(industry, pid) if (industry in INDUSTRIES and pid) else None
    compare_prod = find_product(industry, cpid) if (industry in INDUSTRIES and cpid and cpid != pid) else None
    return ok(check_script_compliance(body.get("text", ""), prod, compare_prod))

@app.post("/api/v1/script/fix")
def api_script_fix():
    """一键合规修复：将敏感/绝对化表述改写为合规表述。"""
    info, denial = current_user(["sales", "admin"])
    if denial: return denial
    body = request.get_json(silent=True) or {}
    text = (body.get("text") or "").strip()
    if not text:
        return err(400, "参数校验失败", {"text": "必填"})
    industry = body.get("industry", "insurance")
    pid = body.get("productId")
    cpid = (body.get("compareProductId") or "").strip()
    prod = find_product(industry, pid) if (industry in INDUSTRIES and pid) else None
    compare_prod = find_product(industry, cpid) if (industry in INDUSTRIES and cpid and cpid != pid) else None
    return ok(fix_script_compliance(text, prod, compare_prod, industry))

@app.post("/api/v1/script/followups")
def api_script_followups():
    """填入二轮接招后，自动推演下一轮客户追问与接招话术。"""
    info, denial = current_user(["sales", "admin"])
    if denial: return denial
    body = request.get_json(silent=True) or {}
    industry = body.get("industry", "insurance")
    pid = body.get("productId")
    if industry not in INDUSTRIES:
        return err(400, "参数校验失败", {"industry": "无效"})
    prod = find_product(industry, pid)
    if not prod:
        return err(404, "资源不存在")
    cpid = (body.get("compareProductId") or "").strip()
    compare_prod = find_product(industry, cpid) if (cpid and cpid != pid) else None
    persona = store.get_script_persona(info["username"])
    if isinstance(body.get("persona"), dict):
        persona = {**persona, **{k: v for k, v in body["persona"].items() if k in store.DEFAULT_SCRIPT_PERSONA}}
    res = predict_next_followups(
        industry, prod,
        current_text=(body.get("text") or "").strip(),
        last_question=(body.get("lastQuestion") or "").strip(),
        last_intent=(body.get("lastIntent") or "").strip(),
        round_num=body.get("round", 2),
        compare_prod=compare_prod,
        persona=persona,
    )
    return ok(res)

@app.post("/api/v1/script/feedback")
def api_script_feedback():
    info, denial = current_user(["sales", "admin"])
    if denial: return denial
    body = request.get_json(silent=True) or {}
    if not body.get("productId"):
        return err(400, "参数校验失败", {"productId": "必填"})
    return ok({"accepted": True})

@app.post("/api/v1/script/polish")
def api_script_polish():
    """AI 润色：销售在会话工作台把草稿交给大模型改写为专业话术。未配置 LLM 时降级为简单清理。"""
    info, denial = current_user(["sales", "admin"])
    if denial: return denial
    body = request.get_json(silent=True) or {}
    draft = (body.get("text") or "").strip()
    if not draft:
        return err(400, "参数校验失败", {"text": "必填"})
    industry = body.get("industry", "insurance")
    scene = body.get("sceneType", "")
    tags = body.get("profileTags", [])
    if llm.llm_configured():
        rules = llm.get_rules_text("script")
        resp = llm.chat([
            {"role": "system", "content":
                f"你是{INDUSTRIES.get(industry, {'label': '销售'})['label']}的资深销售。按以下要点规则润色销售话术：\n{rules}\n"
                "保持原意与事实数字不变，输出一段可直接发送给客户的话术，不要输出其他内容。"},
            {"role": "user", "content":
                f"客户画像标签：{'、'.join(tags) or '未知'}。场景：{scene or '通用'}。\n草稿：{draft}"}],
            max_tokens=600)
        if resp:
            return ok({"text": resp.strip(), "engine": "llm", "aiGenerated": True})
    # 降级：仅做格式清理
    cleaned = re.sub(r"\s+", " ", draft).strip()
    cleaned = cleaned[0].upper() + cleaned[1:] if cleaned and cleaned[0].isascii() else cleaned
    return ok({"text": cleaned, "engine": "rule", "aiGenerated": False})

# ================================================================ 产品详情（消费者/销售可用）
@app.get("/api/v1/products/<industry>/<product_id>")
def api_product_detail(industry, product_id):
    if industry not in INDUSTRIES:
        return err(404, "资源不存在")
    prod = find_product(industry, product_id)
    if not prod:
        return err(404, "资源不存在")
    detail = prod.get("detail") or {"highlights": prod.get("features", []),
                                    "responsibilities": [], "suitable": "", "faq": [], "sections": []}
    return ok({"productId": prod["productId"], "industry": industry, "name": prod["name"],
               "price": prod.get("premium") or prod.get("fee") or prod.get("price"),
               "features": prod.get("features", []), "desc": prod.get("desc", ""),
               "detail": detail})

# ================================================================ 后台管理接口（/api/v1/admin/*）
def check_admin():
    return admin_guard()

@app.get("/api/v1/admin/products")
def admin_products():
    forbidden = check_admin()
    if forbidden: return forbidden
    ind = request.args.get("industry")
    if ind and ind not in INDUSTRIES:
        return err(400, "参数校验失败", {"industry": "无效"})
    return ok({"list": store.list_products(ind, include_off=True)})

@app.post("/api/v1/admin/products")
def admin_product_save():
    forbidden = check_admin()
    if forbidden: return forbidden
    data = request.get_json(silent=True) or {}
    for k in ("industry", "name"):
        if not data.get(k):
            return err(400, "参数校验失败", {k: "必填"})
    if data["industry"] not in INDUSTRIES:
        return err(400, "参数校验失败", {"industry": "须为 insurance/mall/telecom"})
    # 价格：数字或纯数字字符串均可；空/0/负数/非法格式给出可读错误
    price = data.get("price")
    if isinstance(price, str):
        price = price.strip()
        try:
            price = float(price) if price else None
        except ValueError:
            price = None
    if not isinstance(price, (int, float)) or price <= 0:
        return err(400, "参数校验失败", {"price": "须为大于 0 的数字（当前值：" + repr(data.get("price"))[:30] + "）"})
    data["price"] = price
    # detail 是结构化详情对象，单独处理；数字数字符串归一
    if isinstance(data.get("features"), str):
        data["features"] = [f.strip() for f in re.split(r"[,，、]", data["features"]) if f.strip()]
    if data.get("forWho") and isinstance(data["forWho"], str):
        # 允许逗号/顿号分隔文本：转为数组；无法解析时原样丢弃该字段
        items = [s.strip() for s in re.split(r"[,，、\s]", data["forWho"]) if s.strip()]
        data["forWho"] = items if items else None
    pid, action = store.upsert_product(data)
    return ok({"productId": pid, "action": action})

@app.delete("/api/v1/admin/products/<product_id>")
def admin_product_delete(product_id):
    forbidden = check_admin()
    if forbidden: return forbidden
    if not store.delete_product(product_id):
        return err(404, "资源不存在")
    return ok({"deleted": product_id})

@app.post("/api/v1/admin/products/<product_id>/status")
def admin_product_status(product_id):
    forbidden = check_admin()
    if forbidden: return forbidden
    body = request.get_json(silent=True) or {}
    status = body.get("status")
    if status not in ("active", "off"):
        return err(400, "参数校验失败", {"status": "须为 active/off"})
    prod = next(iter([p for p in store.list_products(include_off=True) if p["productId"] == product_id]), None)
    if not prod:
        return err(404, "资源不存在")
    prod["status"] = status
    pid, _ = store.upsert_product(prod)
    return ok({"productId": pid, "status": status})

@app.get("/api/v1/admin/profiles")
def admin_profiles():
    forbidden = check_admin()
    if forbidden: return forbidden
    ind = request.args.get("industry")
    kw = request.args.get("keyword")
    if ind and ind not in INDUSTRIES:
        return err(400, "参数校验失败", {"industry": "无效"})
    return ok({"list": store.list_profiles(ind, kw, request.args.get("salesId"))})

@app.post("/api/v1/admin/profiles")
def admin_profile_save():
    forbidden = check_admin()
    if forbidden: return forbidden
    data = request.get_json(silent=True) or {}
    if not data.get("name"):
        return err(400, "参数校验失败", {"name": "必填"})
    if isinstance(data.get("tags"), str):
        data["tags"] = [t.strip() for t in re.split(r"[,，、]", data["tags"]) if t.strip()]
    if data.get("intentLevel") not in (None, "A", "B", "C"):
        return err(400, "参数校验失败", {"intentLevel": "须为 A/B/C"})
    cid, action = store.upsert_profile(data)
    return ok({"customerId": cid, "action": action})

@app.delete("/api/v1/admin/profiles/<customer_id>")
def admin_profile_delete(customer_id):
    forbidden = check_admin()
    if forbidden: return forbidden
    if not store.delete_profile(customer_id):
        return err(404, "资源不存在")
    return ok({"deleted": customer_id})

@app.get("/api/v1/admin/logs")
def admin_logs():
    forbidden = check_admin()
    if forbidden: return forbidden
    page = request.args.get("page", 1, type=int)
    size = request.args.get("size", 20, type=int)
    return ok(store.list_logs(request.args.get("sessionId"), request.args.get("industry"),
                              request.args.get("keyword"), request.args.get("salesId"),
                              request.args.get("customerId"), request.args.get("customerType"),
                              request.args.get("start"), request.args.get("end"),
                              max(1, page), min(200, max(1, size))))

@app.get("/api/v1/admin/sessions")
def admin_sessions():
    forbidden = check_admin()
    if forbidden: return forbidden
    page = request.args.get("page", 1, type=int)
    size = request.args.get("size", 10, type=int)
    return ok(store.list_sessions(request.args.get("industry"), request.args.get("salesId"),
                                  max(1, page), min(100, max(1, size))))

@app.get("/api/v1/admin/stats")
def admin_stats():
    forbidden = check_admin()
    if forbidden: return forbidden
    return ok(store.stats())

@app.get("/api/v1/admin/users")
def admin_users():
    forbidden = check_admin()
    if forbidden: return forbidden
    return ok({"list": store.list_users(request.args.get("role"))})

@app.post("/api/v1/admin/users")
def admin_user_save():
    forbidden = check_admin()
    if forbidden: return forbidden
    data = request.get_json(silent=True) or {}
    if data.get("role") not in ("admin", "sales", "consumer"):
        return err(400, "参数校验失败", {"role": "须为 admin/sales/consumer"})
    try:
        username, action = store.upsert_user(data)
    except ValueError as e:
        return err(400, str(e))
    return ok({"username": username, "action": action})

@app.delete("/api/v1/admin/users/<username>")
def admin_user_delete(username):
    forbidden = check_admin()
    if forbidden: return forbidden
    if not store.delete_user(username):
        return err(400, "状态冲突", "内置管理员不可删除或用户不存在")
    return ok({"deleted": username})

@app.get("/api/v1/admin/settings")
def admin_settings_get():
    forbidden = check_admin()
    if forbidden: return forbidden
    s = store.get_settings(["llm_base_url", "llm_api_key", "llm_model",
                            "duix_video_api", "duix_tts_api"])
    return ok({**s, "llm_api_key": "***" if s.get("llm_api_key") else "",
               "llmConfigured": llm.llm_configured(),
               "duixAvailable": duix_engine.available()})

@app.post("/api/v1/admin/settings")
def admin_settings_set():
    forbidden = check_admin()
    if forbidden: return forbidden
    data = request.get_json(silent=True) or {}
    pairs = {}
    for k in ("llm_base_url", "llm_api_key", "llm_model", "duix_video_api", "duix_tts_api"):
        if k in data and data[k] != "***":   # 前端回显掩码不覆盖真实值
            pairs[k] = (data[k] or "").strip()
    store.set_settings(pairs)
    return ok({"saved": list(pairs), "llmConfigured": llm.llm_configured(),
               "duixAvailable": duix_engine.available()})

@app.post("/api/v1/admin/settings/test-llm")
def admin_test_llm():
    """连通性测试 + 大模型辅助增强：让模型基于当前规则生成一份规则建议。"""
    forbidden = check_admin()
    if forbidden: return forbidden
    if not llm.llm_configured():
        return err(504, "大模型未配置", "请先在系统设置中填写 base_url / api_key / model")
    resp = llm.chat([{"role": "user", "content": "请用一句话回复：连通测试成功"}], max_tokens=60)
    if resp is None:
        return err(504, "大模型调用失败", "请检查 base_url / api_key / model 是否正确")
    return ok({"reply": resp, "configured": True})

@app.get("/api/v1/admin/rules")
def admin_rules():
    forbidden = check_admin()
    if forbidden: return forbidden
    return ok({"list": store.list_rules(request.args.get("scene"))})

@app.post("/api/v1/admin/rules")
def admin_rule_save():
    forbidden = check_admin()
    if forbidden: return forbidden
    data = request.get_json(silent=True) or {}
    if data.get("scene") not in ("dialog", "script", "qc") or not data.get("content"):
        return err(400, "参数校验失败", {"scene": "须为 dialog/script/qc，content 必填"})
    rid, action = store.upsert_rule(data)
    return ok({"id": rid, "action": action})

@app.delete("/api/v1/admin/rules/<int:rule_id>")
def admin_rule_delete(rule_id):
    forbidden = check_admin()
    if forbidden: return forbidden
    if not store.delete_rule(rule_id):
        return err(404, "资源不存在")
    return ok({"deleted": rule_id})

@app.post("/api/v1/admin/rules/enhance")
def admin_rule_enhance():
    """AI 辅助增强规则：把管理员输入的粗略要点交给大模型扩写为结构化规则。"""
    forbidden = check_admin()
    if forbidden: return forbidden
    body = request.get_json(silent=True) or {}
    draft, scene = body.get("draft"), body.get("scene", "dialog")
    if not draft:
        return err(400, "参数校验失败", {"draft": "必填"})
    if not llm.llm_configured():
        return err(504, "大模型未配置")
    resp = llm.chat([
        {"role": "system", "content":
         "你是销售管理专家。把管理者给出的粗略分析要点扩写为编号化的、可执行的规则清单，"
         "语言精炼、每条一个可检验的要点，不超过8条。"},
        {"role": "user", "content": f"场景：{scene}\n粗略要点：{draft}"}],
        max_tokens=600)
    if resp is None:
        return err(504, "大模型调用失败")
    return ok({"content": resp.strip()})

# ---------------- 销售专属接口 ----------------
@app.get("/api/v1/sales/logs")
def sales_logs():
    """销售查看交流记录：按时间区间 / 用户类型 / 用户名（或编号）筛选；仅看自己的。"""
    info, denial = current_user(["sales", "admin"])
    if denial: return denial
    sales_id = None if info["role"] == "admin" else info["username"]
    page = request.args.get("page", 1, type=int)
    size = request.args.get("size", 20, type=int)
    return ok(store.list_logs(request.args.get("sessionId"), request.args.get("industry"),
                              request.args.get("keyword"), sales_id,
                              request.args.get("customerId"), request.args.get("customerType"),
                              request.args.get("start"), request.args.get("end"),
                              max(1, page), min(200, max(1, size))))

@app.get("/api/v1/sales/sessions")
def sales_sessions():
    info, denial = current_user(["sales", "admin"])
    if denial: return denial
    sales_id = None if info["role"] == "admin" else info["username"]
    page = request.args.get("page", 1, type=int)
    return ok(store.list_sessions(request.args.get("industry"), sales_id, max(1, page), min(100, max(1, request.args.get("size", 10, type=int)))))

@app.get("/api/v1/sales/profiles")
def sales_profiles():
    """销售维护自己的客户画像：默认只返回名下客户；可用 customerType/name 筛选。"""
    info, denial = current_user(["sales", "admin"])
    if denial: return denial
    sales_id = None if info["role"] == "admin" else info["username"]
    return ok({"list": store.list_profiles(request.args.get("industry"),
                                           request.args.get("keyword"), sales_id)})

@app.post("/api/v1/sales/profiles")
def sales_profile_save():
    """销售维护自己的客户画像：仅能新增/编辑 salesId 为自己的记录。"""
    info, denial = current_user(["sales", "admin"])
    if denial: return denial
    data = request.get_json(silent=True) or {}
    if not data.get("name"):
        return err(400, "参数校验失败", {"name": "必填"})
    if isinstance(data.get("tags"), str):
        data["tags"] = [t.strip() for t in re.split(r"[,，、]", data["tags"]) if t.strip()]
    if info["role"] == "sales":
        data["salesId"] = info["username"]   # 强制归属自己
    if data.get("intentLevel") not in (None, "A", "B", "C"):
        return err(400, "参数校验失败", {"intentLevel": "须为 A/B/C"})
    cid, action = store.upsert_profile(data)
    return ok({"customerId": cid, "action": action})

# ================================================================ 数字分身（Duix-Avatar）
import duix as duix_engine

@app.get("/api/v1/admin/avatars")
def admin_avatars():
    """管理员：全量分身列表（含服务可达性）。"""
    forbidden = check_admin()
    if forbidden: return forbidden
    sales_id = request.args.get("salesId")
    return ok({"list": store.list_avatars(sales_id, include_off=True),
               "duixAvailable": duix_engine.available()})

@app.post("/api/v1/admin/avatars")
def admin_avatar_save():
    """管理员代管：为指定销售维护分身。"""
    forbidden = check_admin()
    if forbidden: return forbidden
    data = request.get_json(silent=True) or {}
    if not data.get("name") or not data.get("videoUrl"):
        return err(400, "参数校验失败", {"name": "必填", "videoUrl": "必填"})
    aid, action = store.upsert_avatar(data)
    return ok({"avatarId": aid, "action": action})

@app.delete("/api/v1/admin/avatars/<avatar_id>")
def admin_avatar_delete(avatar_id):
    forbidden = check_admin()
    if forbidden: return forbidden
    if not store.delete_avatar(avatar_id):
        return err(404, "资源不存在")
    return ok({"deleted": avatar_id})

@app.get("/api/v1/avatars")
def api_avatars_list():
    """销售查自己的分身；管理员查全量；消费者查启用分身（用于导购页数字人）。"""
    info, denial = current_user()
    if denial: return denial
    if info["role"] == "admin":
        return ok({"list": store.list_avatars(include_off=True)})
    if info["role"] == "sales":
        return ok({"list": store.list_avatars(sales_id=info["username"], include_off=True)})
    return err(403, "无权限或超出数据范围")

@app.post("/api/v1/avatars")
def api_avatar_save():
    """销售维护自己的数字分身（名称/形象视频/参考音频）；管理员可代管任意销售。"""
    info, denial = current_user(["sales", "admin"])
    if denial: return denial
    data = request.get_json(silent=True) or {}
    if not data.get("name"):
        return err(400, "参数校验失败", {"name": "必填"})
    if not data.get("videoUrl"):
        return err(400, "参数校验失败", {"videoUrl": "分身形象视频路径必填（10秒左右真人出镜口播）"})
    if info["role"] == "sales":
        data["salesId"] = info["username"]
        # 销售只能改自己的
        if data.get("avatarId"):
            old = store.get_avatar(data["avatarId"])
            if old and old["salesId"] != info["username"]:
                return err(403, "无权限或超出数据范围")
    elif not data.get("salesId"):
        return err(400, "参数校验失败", {"salesId": "管理员代管须指定归属销售"})
    aid, action = store.upsert_avatar(data)
    return ok({"avatarId": aid, "action": action})

@app.delete("/api/v1/avatars/<avatar_id>")
def api_avatar_delete(avatar_id):
    info, denial = current_user(["sales", "admin"])
    if denial: return denial
    av = store.get_avatar(avatar_id)
    if not av:
        return err(404, "资源不存在")
    if info["role"] == "sales" and av["salesId"] != info["username"]:
        return err(403, "无权限或超出数据范围")
    store.delete_avatar(avatar_id)
    return ok({"deleted": avatar_id})

@app.post("/api/v1/avatars/train-voice")
def api_avatar_train_voice():
    """模特训练（Duix 第一步）：参考音频 → preprocess_and_tran，产物存入分身 voiceRef。"""
    info, denial = current_user(["sales", "admin"])
    if denial: return denial
    body = request.get_json(silent=True) or {}
    aid, audio = body.get("avatarId"), body.get("audioUrl")
    if not aid or not audio:
        return err(400, "参数校验失败", {"avatarId": "必填", "audioUrl": "必填"})
    av = store.get_avatar(aid)
    if not av:
        return err(404, "资源不存在")
    if info["role"] == "sales" and av["salesId"] != info["username"]:
        return err(403, "无权限或超出数据范围")
    if not duix_engine.available():
        return err(504, "Duix 服务不可达", "本机未部署 Duix.Avatar（需 NVIDIA GPU）。请在系统设置中指向已部署的 GPU 服务地址。")
    try:
        voice_ref = duix_engine.preprocess_and_tran(audio)
    except Exception as e:
        return err(504, "训练接口调用失败", str(e)[:200])
    av["voiceRef"] = voice_ref
    store.upsert_avatar(av)
    return ok({"avatarId": aid, "voiceRef": voice_ref})

@app.post("/api/v1/avatars/speak")
def api_avatar_speak():
    """分身播报：文案 → Duix TTS + 口型视频合成任务。消费者可触发（选分身播报），
    销售可对自己的分身触发；服务不可达时任务落 fallback，前端降级为口型动画。"""
    info, denial = current_user()
    if denial: return denial
    body = request.get_json(silent=True) or {}
    aid, text = body.get("avatarId"), (body.get("text") or "").strip()
    if not aid or not text:
        return err(400, "参数校验失败", {"avatarId": "必填", "text": "必填"})
    if len(text) > 500:
        return err(400, "参数校验失败", {"text": "不超过 500 字"})
    av = store.get_avatar(aid)
    if not av or av["status"] != "active":
        return err(404, "资源不存在")
    if info["role"] == "sales" and av["salesId"] != info["username"]:
        return err(403, "无权限或超出数据范围")
    task_id = store.create_task(aid, av["salesId"], text)
    duix_engine.start_synth_task(task_id, aid, text)
    return ok({"taskId": task_id, "avatarId": aid, "state": "pending"})

@app.get("/api/v1/avatars/tasks/<task_id>")
def api_avatar_task(task_id):
    info, denial = current_user()
    if denial: return denial
    t = store.get_task(task_id)
    if not t:
        return err(404, "资源不存在")
    if info["role"] == "sales" and t["salesId"] != info["username"]:
        return err(403, "无权限或超出数据范围")
    return ok(t)

@app.get("/api/v1/avatars/tasks")
def api_avatar_tasks():
    info, denial = current_user(["sales", "admin"])
    if denial: return denial
    sales_id = None if info["role"] == "admin" else info["username"]
    return ok({"list": store.list_tasks(sales_id=sales_id, limit=20)})

@app.get("/api/v1/avatars/status")
def api_avatar_status():
    """Duix 服务可达性 + 拥有分身数（前端决定数字人形态：真视频/降级动画）。"""
    info, denial = current_user()
    if denial: return denial
    my = store.list_avatars(sales_id=info["username"] if info["role"] == "sales" else None)
    return ok({"duixAvailable": duix_engine.available(),
               "avatarCount": len(my),
               "avatars": [{"avatarId": a["avatarId"], "name": a["name"]} for a in my]})

@app.get("/api/v1/dashboard/stats")
def api_dashboard_stats():
    info, denial = current_user(["sales", "admin"])
    if denial: return denial
    sales_id = None if info["role"] == "admin" else info["username"]
    return ok({
        "reception": {"today": 23, "week": 156},
        "intentDist": {"A高意向": 6, "B中意向": 11, "C低意向": 6},
        "topConcerns": [["保障需求", 18], ["预算", 15], ["教育规划", 12], ["退保顾虑", 9], ["商品品质", 7]],
        "qcAlerts": 4, "scriptAdoption": 0.72, "asrEngine": "vosk-open-source",
        "llmConfigured": llm.llm_configured(),
        "products": [{"productId": p["productId"], "name": p["name"],
                      "price": p.get("premium") or p.get("fee") or p.get("price"),
                      "hitRate": p["hitRate"], "features": p["features"]}
                     for ind in ("insurance", "mall") for p in get_products(ind)],
    })

# 质检关键词库（跨行业通用 + 保险特有）
# kind: violation=违规红线（命中记风险分）；compliance=合规动作（命中是"做了该做的事"，不计违规）
QC_ITEMS = [
    {"itemId": "QC001", "kind": "violation", "name": "销售误导-夸大收益", "desc": "对保险收益/商品效果作绝对化承诺",
     "keywords": ["肯定能", "绝对", "包赚", "稳赚", "保本保息", "百分百", "永久免费"]},
    {"itemId": "QC002", "kind": "compliance", "name": "流程规范-身份核验", "desc": "投保/办理前须完成客户身份核验",
     "keywords": ["身份证", "实名", "核验", "验证码"]},
    {"itemId": "QC003", "kind": "compliance", "name": "流程规范-费用告知", "desc": "须明确告知费用、缴费期、违约条款",
     "keywords": ["保费", "月租", "缴费", "违约金", "费用", "每月"]},
    {"itemId": "QC004", "kind": "compliance", "name": "服务态度-礼貌用语", "desc": "使用问候与结束语敬语",
     "keywords": ["您好", "请问", "感谢", "祝您"]},
    {"itemId": "QC005", "kind": "compliance", "name": "保险合规-免责告知", "desc": "须告知犹豫期、等待期与免责条款",
     "keywords": ["犹豫期", "等待期", "免责", "健康告知", "既往症"]},
]
KEYWORD_EXPANSIONS = {
    "肯定能": ["肯定可以的", "一定能"], "绝对": ["绝对是", "绝对能"], "稳赚": ["肯定赚", "不会亏"],
    "保本保息": ["保本", "保息", "稳赚不赔"], "百分百": ["百分之百", "100%"],
    "身份证": ["证件", "身份证明"], "实名": ["实名认证"], "核验": ["验证", "校验"],
    "保费": ["每年交多少", "一年多少钱", "交多少"], "缴费": ["交费", "存钱"], "违约金": ["解约金", "退保扣"],
    "犹豫期": ["冷静期", "退保期"], "等待期": ["观察期"], "免责": ["不赔", "除外责任"],
    "您好": ["你好"], "请问": ["问一下"], "感谢": ["谢谢"], "祝您": ["祝你"],
}

def qc_search(texts, qc_item_id=None, top_k=5):
    items = {i["itemId"]: i for i in QC_ITEMS}
    item_ids = [qc_item_id] if qc_item_id else list(items)
    expanded = {}
    for iid in item_ids:
        words = set(items[iid]["keywords"])
        for kw in items[iid]["keywords"]:
            words.update(KEYWORD_EXPANSIONS.get(kw, []))
        expanded[iid] = words
    out = []
    for idx, text in enumerate(texts):
        hits = []
        for iid in item_ids:
            for w in expanded[iid]:
                if w and w in text:
                    precise = w in items[iid]["keywords"]
                    hits.append({"itemId": iid, "kind": items[iid].get("kind", "violation"),
                                 "itemName": items[iid]["name"], "keyword": w,
                                 "confidence": 0.95 if precise else 0.75,
                                 "source": "原始关键词" if precise else "关键词扩展"})
        hits.sort(key=lambda h: -h["confidence"])
        out.append({"index": idx, "text": text, "candidates": len(hits), "hits": hits[:top_k]})
    return out

def qc_analyze_llm(texts):
    """质检智能分析：LLM（后台"质检分析要点"规则）优先，降级关键词检索。
    降级引擎只对 kind=violation（违规红线）记风险分；compliance 命中显示为合规动作确认。"""
    if llm.llm_configured():
        rules = llm.get_rules_text("qc")
        resp = llm.chat_json([
            {"role": "system", "content":
                "你是销售合规质检专家。严格按以下分析要点规则逐条质检：\n" + rules},
            {"role": "user", "content":
                "待检文本列表：\n" + "\n".join(f"[{i}] {t}" for i, t in enumerate(texts)) +
                '\n输出 JSON：{"results":[{"index":0,"violations":[{"level":"严重|提示","type":"违规类型",'
                '"quote":"原文片段","advice":"整改建议"}],"riskScore":0-100,"comment":"总体评价"}]}'},
        ])
        if resp and isinstance(resp.get("results"), list):
            by_idx = {r.get("index"): r for r in resp["results"]}
            out = []
            for i, t in enumerate(texts):
                r = by_idx.get(i, {})
                out.append({"index": i, "text": t, "engine": "llm",
                            "violations": r.get("violations", []),
                            "riskScore": r.get("riskScore", 0),
                            "comment": r.get("comment", "")})
            return out
    # 降级：关键词检索。违规红线命中才计违规；合规动作命中不计分（避免"做了核验/用了礼貌用语"被误判违规）
    kw = qc_search(texts)
    out = []
    for r in kw:
        violations, compliance = [], []
        for h in r["hits"]:
            entry = {"level": "严重" if h["confidence"] >= 0.9 else "提示",
                     "type": h["itemName"], "quote": h["keyword"],
                     "advice": "替换为合规表述" if h["kind"] == "violation" else "确认无误"}
            if h["kind"] == "violation":
                violations.append(entry)
            else:
                compliance.append(entry)
        out.append({"index": r["index"], "text": r["text"], "engine": "rule",
                    "violations": violations,
                    "complianceConfirmed": compliance,
                    "riskScore": min(90, 25 * len(violations)),
                    "comment": ("命中违规红线，建议人工复核" if violations
                                else "未发现违规红线" + ("，含合规动作确认" if compliance else ""))})
    return out

@app.post("/api/v1/qc/semantic-search")
def api_qc_search():
    body = request.get_json(silent=True) or {}
    texts = body.get("texts")
    if not texts or not isinstance(texts, list):
        return err(400, "参数校验失败", {"texts": "必填且为数组"})
    return ok({"results": qc_analyze_llm(texts)})

@app.get("/api/v1/qc/items")
def api_qc_items():
    return ok({"list": QC_ITEMS})

# 接待对话分析（保险场景示例）
DEMO_DIALOGS = {
    "insurance": [
        {"role": "customer", "text": "你好，我想给全家配一些保险，孩子5岁，我和爱人都是35岁。"},
        {"role": "agent", "text": "您好，感谢咨询。请问您家庭年缴预算大概多少呢？"},
        {"role": "customer", "text": "一年一万五以内吧，孩子要上学想先配教育金和大病保障。"},
        {"role": "agent", "text": "明白，重疾和医疗是基础，教育金属于长期规划。您对保额有什么期望吗？"},
        {"role": "customer", "text": "重疾最好三十万以上，不过缴费时间太久的话退保会不会扣很多钱？"},
        {"role": "agent", "text": "有犹豫期和现金价值规则，退保确实会有损失，我先跟您把条款讲清楚。"},
    ],
    "mall": [
        {"role": "customer", "text": "你好，想给爸妈买个礼物，预算五百以内。"},
        {"role": "agent", "text": "您好，是偏向健康类还是实用类呢？比如按摩仪或者保温杯。"},
        {"role": "customer", "text": "按摩仪吧，不过有点担心质量，好评率高吗？"},
    ],
    "telecom": [
        {"role": "customer", "text": "想换套餐，流量30G，要装宽带，家里两个人用，预算一百三左右。"},
        {"role": "agent", "text": "好的，合约期24个月，提前解约有违约金，先跟您说明。"},
    ],
}

@app.get("/api/v1/dialog/demo")
def api_dialog_demo():
    ind = request.args.get("industry", "insurance")
    return ok({"industry": ind, "dialog": DEMO_DIALOGS.get(ind, DEMO_DIALOGS["insurance"])})

def analyze_dialog(dialog):
    cust = "".join(d["text"] for d in dialog if d["role"] == "customer")
    lower = cust.lower()
    # 保险意图
    intents = {"保险配置": 0, "商城购物": 0, "套餐办理": 0, "售后咨询": 0}
    if re.search(r"保险|重疾|医疗|意外|教育金|养老|寿险|保额|投保", lower):
        intents["保险配置"] += 2
    if re.search(r"买|礼物|送|商品|下单|购物", lower):
        intents["商城购物"] += 1
    if re.search(r"套餐|流量|宽带|换卡", lower):
        intents["套餐办理"] += 1
    if re.search(r"退保|投诉|理赔|退款", lower):
        intents["售后咨询"] += 1
    intent_label = max(intents, key=intents.get) if max(intents.values()) else "一般咨询"
    concern_map = {"保障需求": r"保险|重疾|医疗|意外|保障", "教育规划": r"教育|上学|大学",
                   "养老规划": r"养老|退休", "预算": r"预算|多少钱|费用|以内",
                   "退保顾虑": r"退保|违约金|扣钱", "商品品质": r"质量|好评|靠谱",
                   "宽带需求": r"宽带|WiFi|wifi"}
    concerns = [k for k, pat in concern_map.items() if re.search(pat, lower)]
    resistances = []
    if re.search(r"退保|违约金|扣钱|太久", lower): resistances.append("条款/费用顾虑")
    if re.search(r"太贵|便宜|预算.*以内|不超过", lower): resistances.append("价格敏感")
    if re.search(r"质量|担心|靠谱吗|真的吗", lower): resistances.append("信任顾虑")
    score = 55 + min(15, len(concerns) * 3) - min(25, len(resistances) * 8)
    if intents["保险配置"] or intents["商城购物"] or intents["套餐办理"]:
        score += 10
    if re.search(r"想配|要买|先配|就买|可以办", lower):
        score += 12
    score = max(5, min(95, score + random.randint(-3, 3)))
    level = "A高意向" if score >= 70 else ("B中意向" if score >= 45 else "C低意向")
    profile = []
    if re.search(r"孩子|儿子|女儿|宝宝", lower): profile.append("有孩家庭")
    if re.search(r"爸妈|父母|老人", lower): profile.append("孝心消费")
    if re.search(r"教育金|上学|大学", lower): profile.append("教育规划")
    if re.search(r"养老|退休", lower): profile.append("养老规划")
    if re.search(r"预算|以内", lower): profile.append("预算明确")
    summary = f"客户{'、'.join(concerns[:2]) or '综合'}需求明确，判定意图为{intent_label}，意向等级{level}（{score}分）。"
    if resistances:
        summary += f"存在{'、'.join(resistances)}，需针对性化解。"
    actions = ["针对客户顾虑点逐条出示条款/凭证说明"]
    if "有孩家庭" in profile:
        actions.append("推荐少儿重疾+教育金组合方案，出具家庭保障计划书")
    if "孝心消费" in profile:
        actions.append("优先展示适合长辈的健康类商品，强调好评与售后")
    if intents["保险配置"]:
        actions.append("24小时内跟进：发送电子计划书并预约二次沟通")
    if intents["商城购物"]:
        actions.append("发送商品卡片与优惠信息，运用虚拟导购优惠券促单")
    actions.append("生成个性化话术并标记AI来源，跟进后记录质检")
    return {"intent": intent_label, "intentLevel": level, "intentScore": score,
            "concerns": concerns, "resistances": resistances, "profileTags": profile,
            "summary": summary, "actions": actions, "aiGenerated": True}

@app.post("/api/v1/guide/chat")
def api_guide_chat():
    """3D虚拟IP导购：三角色可用（消费者主入口）。每轮落库并绑定销售人员。"""
    body = request.get_json(silent=True) or {}
    text = (body.get("text") or "").strip()
    industry = body.get("industry", "mall")
    if not text:
        return err(400, "参数校验失败", {"text": "必填"})
    if industry not in INDUSTRIES:
        return err(400, "参数校验失败", {"industry": "无效"})
    session_id = body.get("sessionId") or uuid.uuid4().hex[:12]
    source = "voice" if body.get("source") == "voice" else "text"
    # 归属销售：显式传入 > 登录销售本人 > 消费者绑定销售
    sales_id = body.get("salesId")
    info, _ = current_user()
    if not sales_id and info and info["role"] == "sales":
        sales_id = info["username"]
    customer_id = body.get("customerId")
    if not customer_id and info and info["role"] == "consumer":
        customer_id = info["username"]
    customer_type = body.get("customerType")
    if not customer_type and customer_id:
        prof = store.get_profile(customer_id)
        customer_type = prof["customerType"] if prof else None
    result = guide_chat(text, industry)
    store.log_chat(session_id, industry, "user", text, source=source,
                   customer_id=customer_id, sales_id=sales_id, customer_type=customer_type)
    store.log_chat(session_id, industry, "bot", result["reply"],
                   slots=result.get("slots"), recommendations=result.get("recommendations"),
                   customer_id=customer_id, sales_id=sales_id, customer_type=customer_type)
    merged = store.merge_profile_from_chat(industry, result.get("tags") or [],
                                           customer_id=customer_id, sales_id=sales_id)
    if merged:
        result["profileMerged"] = merged
    result["sessionId"] = session_id
    return ok(result)

def analyze_dialog_llm(dialog, logs_text=None):
    if llm.llm_configured():
        rules = llm.get_rules_text("dialog")
        lines = "\n".join(f"{d['role']}：{d['text']}" for d in dialog)
        user_content = f"对话记录：\n{lines}"
        if logs_text:
            user_content += f"\n\n关联历史交流记录：\n{logs_text[:3000]}"
        resp = llm.chat_json([
            {"role": "system", "content":
                "你是保险与零售行业的销售接待分析专家。严格按以下分析要点规则输出结论：\n" + rules},
            {"role": "user", "content": user_content +
                '\n输出 JSON：{"intent":"判定意图","intentLevel":"A高意向|B中意向|C低意向","intentScore":0-100整数,'
                '"concerns":["关注点"],"resistances":["抗性点"],"profileTags":["标签"],'
                '"summary":"接待摘要","actions":["行动建议"],"riskNotes":"合规风险提示，无则空字符串"}'},
        ])
        if resp and resp.get("summary"):
            resp.setdefault("intent", "咨询")
            resp.setdefault("intentLevel", "B中意向")
            resp.setdefault("intentScore", 55)
            resp.setdefault("concerns", []); resp.setdefault("resistances", [])
            resp.setdefault("profileTags", []); resp.setdefault("actions", [])
            resp.setdefault("riskNotes", "")
            return {**resp, "aiGenerated": True, "engine": "llm"}
    return {**analyze_dialog(dialog), "engine": "rule"}

@app.post("/api/v1/dialog/analyze")
def api_dialog_analyze():
    """接待分析：销售角色可用。支持传入 logIds 将所选历史交流记录一并交给大模型分析。"""
    info, denial = current_user(["sales", "admin"])
    if denial: return denial
    body = request.get_json(silent=True) or {}
    dialog = body.get("dialog")
    logs_text = None
    log_ids = body.get("logIds")
    if log_ids:
        logs = store.list_logs(page=1, size=50)
        picked = [l for l in logs["list"] if l["id"] in log_ids]
        if picked:
            logs_text = "\n".join(f"[{l['createdAt']} {l['role']}] {l['text']}" for l in picked)
    if not dialog or not isinstance(dialog, list):
        # 允许仅传 logIds：从日志构造对话
        if logs_text:
            dialog = [{"role": "customer", "text": logs_text}]
        else:
            return err(400, "参数校验失败", {"dialog": "必填且为数组"})
    for d in dialog:
        if not isinstance(d, dict) or d.get("role") not in ("agent", "customer") or not d.get("text"):
            return err(400, "参数校验失败", {"dialog": "每条须含 role 与 text"})
    return ok(analyze_dialog_llm(dialog, logs_text))

# ================================================================ 前端
@app.get("/")
def index():
    return send_from_directory(BASE, "index.html")

@app.get("/<path:filename>")
def static_files(filename):
    return send_from_directory(BASE, filename)

if __name__ == "__main__":
    import os
    # 容器内必须监听 0.0.0.0（Docker 端口转发到容器 IP，非容器回环）；
    # 本地开发默认 127.0.0.1，可用环境变量 HOST 覆盖。
    host = os.environ.get("HOST", "0.0.0.0" if os.environ.get("DOCKER") else "127.0.0.1")
    print(f"智慧营销助手启动: http://{host}:8800")
    app.run(host=host, port=8800, debug=False)
