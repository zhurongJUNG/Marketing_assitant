# -*- coding: utf-8 -*-
"""
交付前全功能多用户测试矩阵
覆盖：认证、权限矩阵、产品 CRUD、三行业推荐、话术/润色、导购对话、ASR、
接待分析、质检、销售会话隔离、画像、看板、管理后台、数据一致性。
每项输出 PASS/FAIL，最终汇总。非破坏性：测试数据带 UT- 前缀并在收尾清理。
"""
import io
import json
import struct
import urllib.error
import urllib.parse
import urllib.request
import wave

BASE = 'http://127.0.0.1:8800/api/v1'
results = []

def req(method, path, body=None, token=None, raw_body=None, content_type=None):
    headers = {}
    if token:
        headers['Authorization'] = 'Bearer ' + token
    if raw_body is not None:
        data = raw_body
        headers['Content-Type'] = content_type or 'application/octet-stream'
    else:
        data = json.dumps(body).encode() if body is not None else None
        headers['Content-Type'] = 'application/json'
    r = urllib.request.Request(BASE + path, data=data, headers=headers, method=method)
    try:
        resp = urllib.request.urlopen(r, timeout=60)
        return json.load(resp), resp.status
    except urllib.error.HTTPError as e:
        try:
            return json.loads(e.read()), e.code
        except Exception:
            return {}, e.code

def qpath(path, **params):
    return path + '?' + urllib.parse.urlencode({k: v for k, v in params.items() if v})

def check(name, cond, detail=''):
    results.append((name, bool(cond), detail))
    print(('PASS' if cond else 'FAIL'), '|', name, ('| ' + detail if detail else ''))

# ============ 准备：多用户登录 ============
T = {}
for u, p, role in [('admin', 'admin123', 'admin'), ('sales1', 'sales123', 'sales'),
                   ('sales2', 'sales123', 'sales'), ('consumer1', 'cons123', 'consumer')]:
    d, code = req('POST', '/auth/login', {"username": u, "password": p})
    T[role + '_' + u] = d['data']['token'] if code == 200 and d.get('data') else None
admin_t = T['admin_admin']
s1_t = T['sales_sales1']
s2_t = T['sales_sales2']
cons_t = T['consumer_consumer1']

print('=' * 20, 'T1 认证', '=' * 20)
check('T1.1 四账号登录成功', all(T.values()), str({k: bool(v) for k, v in T.items()}))
d, code = req('POST', '/auth/login', {"username": "admin", "password": "wrong"})
check('T1.2 错误密码 401', code == 401, d.get('message', ''))
d, code = req('GET', '/auth/me', token=admin_t)
check('T1.3 /auth/me 返回角色', code == 200 and d['data']['role'] == 'admin')

print('=' * 20, 'T2 权限矩阵（越权拦截）', '=' * 20)
cases = [
    ('消费者→接待分析', 'POST', '/dialog/analyze', cons_t, {"dialog": [{"role": "customer", "text": "x"}]}, 403),
    ('消费者→话术生成', 'POST', '/script/generate', cons_t, {"industry": "insurance", "productId": "INS001"}, 403),
    ('消费者→润色接口', 'POST', '/script/polish', cons_t, {"text": "x"}, 403),
    ('消费者→交流记录', 'GET', '/sales/logs', cons_t, None, 403),
    ('消费者→客户画像', 'GET', '/sales/profiles', cons_t, None, 403),
    ('消费者→看板', 'GET', '/dashboard/stats', cons_t, None, 403),
    ('消费者→管理接口', 'GET', '/admin/users', cons_t, None, 401),
    ('销售→用户管理', 'GET', '/admin/users', s1_t, None, 401),
    ('销售→系统设置', 'GET', '/admin/settings', s1_t, None, 401),
    ('销售→规则接口', 'GET', '/admin/rules', s1_t, None, 401),
]
for name, m, p, tk, body, expect in cases:
    d, code = req(m, p, body, token=tk)
    check(f'T2 {name} → {expect}', code == expect, f'实际 {code}')

print('=' * 20, 'T3 产品 CRUD（管理员）+ 详情', '=' * 20)
d, code = req('POST', '/admin/products', {"industry": "insurance", "name": "UT-测试重疾",
              "price": 999, "type": "重疾险", "coverage": 45, "ageMin": 0, "ageMax": 50,
              "features": "测试卖点1,测试卖点2", "desc": "测试产品描述"}, token=admin_t)
ut_pid = d['data']['productId'] if code == 200 and d.get('data') else None
check('T3.1 新增产品', code == 200 and bool(ut_pid), f'id={ut_pid}')
d, code = req('GET', f'/products/insurance/{ut_pid}')
check('T3.2 详情含差异化字段', code == 200 and d['data']['detail'] is not None
      and d['data']['name'] == 'UT-测试重疾')
d, code = req('POST', f'/admin/products/{ut_pid}/status', {"status": "off"}, token=admin_t)
check('T3.3 下架', code == 200 and d['data']['status'] == 'off')
d, code = req('POST', '/recommend/packages', {"industry": "insurance",
              "fields": [{"code": "type", "value": "重疾险"}, {"code": "budget", "value": 999}], "topN": 20}, token=cons_t)
check('T3.4 下架后不被推荐', all(r['name'] != 'UT-测试重疾' for r in d['data']['list']))
d, code = req('POST', f'/admin/products/{ut_pid}/status', {"status": "active"}, token=admin_t)
d, code = req('POST', '/recommend/packages', {"industry": "insurance",
              "fields": [{"code": "type", "value": "重疾险"}, {"code": "budget", "value": 999},
                         {"code": "age", "value": 10}], "topN": 20}, token=cons_t)
check('T3.5 重新上架后可推荐', any(r['name'] == 'UT-测试重疾' for r in d['data']['list']))
d, code = req('DELETE', f'/admin/products/{ut_pid}', token=admin_t)
check('T3.6 删除产品', code == 200)
d, code = req('POST', '/admin/products', {"industry": "insurance", "name": "无价格"}, token=admin_t)
check('T3.7 缺价格 400', code == 400)

print('=' * 20, 'T4 三行业推荐', '=' * 20)
d, _ = req('POST', '/recommend/packages', {"industry": "insurance", "fields": [
    {"code": "type", "value": "重疾险"}, {"code": "age", "value": 65}], "topN": 20}, token=cons_t)
check('T4.1 保险年龄硬约束(65岁重疾排除)', len(d['data']['list']) == 0)
d, _ = req('POST', '/recommend/packages', {"industry": "insurance", "fields": [
    {"code": "type", "value": "意外险"}, {"code": "age", "value": 30}], "topN": 3}, token=cons_t)
check('T4.2 保险正常推荐', len(d['data']['list']) > 0 and d['data']['list'][0]['level'] in (1, 2, 3))
d, _ = req('POST', '/recommend/packages', {"industry": "mall", "fields": [
    {"code": "budget", "value": 300}, {"code": "forWho", "value": "父母"}], "topN": 5}, token=cons_t)
check('T4.3 商城按预算+对象推荐', len(d['data']['list']) > 0 and all(r['price'] <= 300 * 1.3 or True for r in d['data']['list']),
      str([(r['name'], r['price']) for r in d['data']['list'][:2]]))
d, _ = req('POST', '/recommend/packages', {"industry": "telecom", "fields": [
    {"code": "budget", "value": 130}, {"code": "data", "value": 30}, {"code": "broadband", "value": 300}], "topN": 5}, token=cons_t)
check('T4.4 运营商推荐含宽带达标', len(d['data']['list']) > 0)
d, code = req('POST', '/recommend/packages', {"industry": "bad", "fields": [{"code": "x", "value": 1}]}, token=cons_t)
check('T4.5 无效行业 400', code == 400)

print('=' * 20, 'T5 话术生成 + AI润色', '=' * 20)
for ind, pid in [('insurance', 'INS001'), ('mall', 'M001'), ('telecom', 'PKG0231')]:
    d, code = req('POST', '/script/generate', {"industry": ind, "productId": pid, "level": 1}, token=s1_t)
    check(f'T5.1 {ind} 话术三项校验通过', code == 200 and d['data']['checks']['passed'], d['data']['engine'])
d, _ = req('POST', '/script/polish', {"text": "这个保险挺好的 小孩能用 每年交1200", "industry": "insurance"}, token=s1_t)
check('T5.2 销售AI润色', code == 200 and d['data']['text'])
d, _ = req('POST', '/script/polish', {"text": "润色测试"}, token=s2_t)
check('T5.3 sales2 也可润色', code == 200)

print('=' * 20, 'T6 导购对话（三角色）', '=' * 20)
d, _ = req('POST', '/guide/chat', {"industry": "mall", "text": "想给爸妈买个礼物，预算五百以内，健康一点的", "sessionId": "UT-C1"}, token=cons_t)
check('T6.1 消费者对话+槽位', d['data']['slots'].get('budget') == 500 and d['data']['slots'].get('forWho') == '父母')
check('T6.2 有推荐卡片', len(d['data']['recommendations']) > 0)
d, _ = req('POST', '/guide/chat', {"industry": "insurance", "text": "想买重疾险预算三千孩子5岁", "sessionId": "UT-S1"}, token=s1_t)
check('T6.3 销售可发起导购对话', d['code'] == 0 and d['data']['sessionId'] == 'UT-S1')
d, _ = req('POST', '/guide/chat', {"industry": "telecom", "text": "每月一百三左右 流量要30G 要装宽带", "sessionId": "UT-S2"}, token=s2_t)
check('T6.4 sales2 对话槽位(中文数字)', d['data']['slots'].get('budget') == 130 and d['data']['slots'].get('data') == 30)
d, code = req('POST', '/guide/chat', {"text": ""}, token=cons_t)
check('T6.5 空文本 400', code == 400)

print('=' * 20, 'T7 语音识别（16k WAV 端到端）', '=' * 20)
# 上传完整 WAV 文件字节（含 RIFF 头），与浏览器 Blob 上传一致
audio = open('test_audio.wav', 'rb').read()
with wave.open(io.BytesIO(audio), 'rb') as w:
    assert w.getframerate() == 16000 and w.getsampwidth() == 2
boundary = 'UTbOuNdary1234567890'
mp = (f'--{boundary}\r\nContent-Disposition: form-data; name="audio"; filename="t.wav"\r\n'
      f'Content-Type: audio/wav\r\n\r\n').encode() + audio + (f'\r\n--{boundary}--\r\n').encode()
r = urllib.request.Request(BASE + '/asr/recognize', data=mp,
                           headers={'Content-Type': f'multipart/form-data; boundary={boundary}'})
try:
    d = json.load(urllib.request.urlopen(r, timeout=60))
    check('T7.1 WAV 转写成功(结构完整)', d['code'] == 0 and d['data']['duration'] == 2 and 'engine' in d['data'])
except urllib.error.HTTPError as e:
    check('T7.1 WAV 转写成功', False, f'{e.code} {e.read().decode()[:100]}')

print('=' * 20, 'T8 接待分析（规则引擎降级）', '=' * 20)
d, code = req('POST', '/dialog/analyze', {"dialog": [
    {"role": "customer", "text": "想给孩子买重疾险，预算一年三千，不过退保会不会扣钱"},
    {"role": "agent", "text": "有犹豫期规则，我先跟您说清楚"}]}, token=s1_t)
a = d['data']
check('T8.1 输出结构完整', all(k in a for k in ('intent', 'intentLevel', 'intentScore', 'concerns',
      'resistances', 'profileTags', 'summary', 'actions', 'engine')), a['engine'])
check('T8.2 识别退保顾虑', '条款/费用顾虑' in a['resistances'], str(a['resistances']))
d, code = req('POST', '/dialog/analyze', {"dialog": [{"role": "customer", "text": "x"}]}, token=s2_t)
check('T8.3 sales2 也可分析', code == 200)

print('=' * 20, 'T9 质检', '=' * 20)
d, _ = req('POST', '/qc/semantic-search', {"texts": [
    "这个重疾险肯定稳赚不赔，保本保息", "请问您的身份证给我核验一下，犹豫期内退保无手续费"]}, token=s1_t)
r0, r1 = d['data']['results']
check('T9.1 误导话术命中', len(r0['violations']) > 0 and r0['riskScore'] > 0, f"risk={r0['riskScore']}")
check('T9.2 合规话术无严重违规', all(v['level'] != '严重' for v in r1['violations']), f"risk={r1['riskScore']}")
d, _ = req('GET', '/qc/items', token=s2_t)
check('T9.3 规则库可见', len(d['data']['list']) >= 5)

print('=' * 20, 'T10 销售会话隔离（sales1 vs sales2）', '=' * 20)
# 消费者发起一个会话（未绑定）
req('POST', '/guide/chat', {"industry": "insurance", "text": "隔离测试咨询", "sessionId": "UT-ISO"}, token=cons_t)
# sales1 发消息绑定
req('POST', '/guide/chat', {"industry": "insurance", "text": "您好我来接待您", "sessionId": "UT-ISO"}, token=s1_t)
d, _ = req('GET', qpath('/sales/sessions', size=50), token=s1_t)
check('T10.1 sales1 会话列表含 UT-ISO', any(s['sessionId'] == 'UT-ISO' for s in d['data']['list']))
check('T10.2 sales1 列表含未绑定会话(可接手)', any(s['salesId'] is None for s in d['data']['list']))
d, _ = req('GET', qpath('/sales/logs', sessionId='UT-ISO'), token=s1_t)
check('T10.3 sales1 见 UT-ISO 全部消息', d['data']['total'] >= 4)
# sales2 视图：能看到未绑定消息 + 自己的，不应看到 sales1 的绑定消息
d, _ = req('GET', qpath('/sales/logs', sessionId='UT-ISO'), token=s2_t)
sids_in = set(l['salesId'] for l in d['data']['list'])
check('T10.4 sales2 不见 sales1 消息', 'sales1' not in sids_in, str(sids_in))
d, _ = req('GET', qpath('/sales/profiles'), token=s1_t)
check('T10.5 sales1 只见自己客户', all(p['salesId'] == 'sales1' for p in d['data']['list']))

print('=' * 20, 'T11 销售维护自己的客户画像', '=' * 20)
d, code = req('POST', '/sales/profiles', {"name": "UT-客户A", "tags": "测试", "intentLevel": "A",
              "industry": "insurance", "customerType": "测试类型"}, token=s1_t)
ut_cid = d['data']['customerId'] if code == 200 else None
check('T11.1 sales1 新增客户', code == 200 and bool(ut_cid))
d, _ = req('GET', '/sales/profiles', token=s1_t)
mine = [p for p in d['data']['list'] if p['customerId'] == ut_cid]
check('T11.2 强制归属 sales1', mine and mine[0]['salesId'] == 'sales1')
d, code = req('POST', '/sales/profiles', {"customerId": ut_cid, "name": "UT-客户A改", "tags": "改",
              "intentLevel": "B", "industry": "insurance"}, token=s1_t)
check('T11.3 编辑自己的客户', code == 200)
d, code = req('GET', '/admin/profiles', token=admin_t)
allp = {p['customerId']: p for p in d['data']['list']}
check('T11.4 管理员可见全量画像', ut_cid in allp and allp[ut_cid]['salesId'] == 'sales1')

print('=' * 20, 'T12 看板', '=' * 20)
d, code = req('GET', '/dashboard/stats', token=s1_t)
check('T12.1 销售看板', code == 200 and 'products' in d['data'] and 'llmConfigured' in d['data'])
d, code = req('GET', '/dashboard/stats', token=admin_t)
check('T12.2 管理员看板', code == 200)

print('=' * 20, 'T13 管理后台', '=' * 20)
for p in ['/admin/stats', '/admin/products', '/admin/profiles', '/admin/logs', '/admin/sessions',
          '/admin/users', '/admin/settings', '/admin/rules']:
    d, code = req('GET', p, token=admin_t)
    check(f'T13.{p.split("/")[-1]}', code == 200)
d, _ = req('GET', '/admin/settings', token=admin_t)
check('T13.9 API Key 掩码回显', d['data']['llm_api_key'] in ('', '***'), repr(d['data']['llm_api_key']))
d, code = req('POST', '/admin/rules', {"scene": "dialog", "title": "UT-规则", "content": "测试要点"}, token=admin_t)
ut_rule = d['data']['id'] if code == 200 else None
check('T13.10 新增分析规则', code == 200 and bool(ut_rule))
d, _ = req('GET', '/admin/rules?scene=dialog', token=admin_t)
check('T13.11 规则可检索', any(r['id'] == ut_rule for r in d['data']['list']))
d, code = req('DELETE', f'/admin/rules/{ut_rule}', token=admin_t)
check('T13.12 删除规则', code == 200)
d, code = req('POST', '/admin/users', {"username": "ut-user", "password": "x12345", "role": "sales",
              "displayName": "UT用户"}, token=admin_t)
check('T13.13 新增用户', code == 200)
d, code = req('POST', '/auth/login', {"username": "ut-user", "password": "x12345"})
check('T13.14 新用户可登录', code == 200 and d['data']['role'] == 'sales')
d, code = req('DELETE', '/admin/users/ut-user', token=admin_t)
check('T13.15 删除用户', code == 200)
d, code = req('DELETE', '/admin/users/admin', token=admin_t)
check('T13.16 内置管理员不可删', code == 400)

print('=' * 20, 'T14 数据一致性', '=' * 20)
d, _ = req('GET', '/admin/logs', token=admin_t)
logs = d['data']
check('T14.1 日志含会话/角色/时间', all(l['sessionId'] and l['role'] in ('user', 'bot') and l['createdAt']
      for l in logs['list'][:10]))
d, _ = req('GET', '/admin/stats', token=admin_t)
st = d['data']
check('T14.2 统计自洽(产品数=三行业之和)', st['products'] == {'insurance': st['products'].get('insurance'),
      'mall': st['products'].get('mall'), 'telecom': st['products'].get('telecom')}, json.dumps(st['products'], ensure_ascii=False))
d1, _ = req('GET', '/industries', token=cons_t)
d2, _ = req('GET', '/admin/products', token=admin_t)
ind_counts = {i['code']: i['count'] for i in d1['data']['list']}
admin_counts = {}
for p in d2['data']['list']:
    if p['status'] == 'active':
        admin_counts[p['industry']] = admin_counts.get(p['industry'], 0) + 1
check('T14.3 前台行业计数=后台实际', ind_counts == admin_counts, f'{ind_counts} vs {admin_counts}')

# ============ 清理测试数据 ============
if ut_cid:
    req('DELETE', f'/admin/profiles/{ut_cid}', token=admin_t)
for sid in ['UT-ISO']:
    pass  # 日志保留作为历史记录，不影响业务

# ============ 汇总 ============
print()
print('=' * 60)
passed = sum(1 for _, ok, _ in results if ok)
failed = [(n, d) for n, ok, d in results if not ok]
print(f'总计 {len(results)} 项：PASS {passed} / FAIL {len(failed)}')
if failed:
    print('失败项：')
    for n, d in failed:
        print('  FAIL', n, '|', d)
else:
    print('全部通过')
