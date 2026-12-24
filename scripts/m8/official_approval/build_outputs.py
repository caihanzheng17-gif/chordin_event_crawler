import csv, hashlib, json, re
from pathlib import Path
from html.parser import HTMLParser
from datetime import datetime, timezone
from pypdf import PdfReader
R=Path(__file__).resolve().parents[3] / 'tests' / 'fixtures' / 'm8_official_approval_validation'
class Tables(HTMLParser):
    def __init__(self): super().__init__(); self.rows=[]; self.row=None; self.cell=None
    def handle_starttag(self,t,a):
        if t=='tr': self.row=[]
        elif t in ('td','th') and self.row is not None: self.cell=[]
    def handle_data(self,d):
        d=d.strip()
        if d and self.cell is not None: self.cell.append(d)
    def handle_endtag(self,t):
        if t in ('td','th') and self.cell is not None: self.row.append(' '.join(self.cell)); self.cell=None
        elif t=='tr' and self.row is not None: self.rows.append(self.row); self.row=None

def rows(rel):
    p=Tables(); p.feed((R/'raw'/rel).read_text(errors='replace')); return p.rows

def flat(rel):
    s=(R/'raw'/rel).read_text(errors='replace'); return re.sub(r'\s+',' ',re.sub(r'<[^>]+>',' ',s))
# Cache selected actual records parsed from downloaded response bodies.
rec=[]
def add(source,permit,title,org,approval,dates,venue,sessions,artists,url,notes=''):
    rec.append(dict(source=source,permit_no=permit,title=title,organizer=org,approval_date=approval,performance_dates=dates,venue=venue,sessions=sessions,artists=artists,source_url=url,notes=notes))
# Beijing official detail + PDF were both downloaded; PDF selectable text confirms these fields.
add('Beijing MCT bureau','110000522026000524','琴韵流光——沈凡秀与朋友们的管风琴音乐会（变更）','北京国家大剧院演艺中心有限责任公司','2026-11-26','2026-12-05','国家大剧院绿心剧场','1','沈凡秀与朋友们','https://banshi.whlyj.beijing.gov.cn/cms/web/whj/content.jsp?id=7998386739621647','PDF selectable text; approval id 11000012120260412')
# Guangzhou official weekly list, choose actual classical/symphonic row.
gz=rows('guangzhou/weekly_post_11134280.html')
for row in gz:
    if len(row)>=8 and row[0]=='13':
        add('Guangzhou MCT bureau',row[2],row[5],row[3],row[1],row[7],row[6],'2027-05-29/30','ARNOLD WILLIAM ROTH 等 198 人', 'http://wglj.gz.gov.cn/zwgk/xyxxsgs/xzxk/content/post_11134280.html','weekly list row; address field is source-provided venue/address string')
latest=rows('guangzhou/latest_week_20261211_17.html')
for row in latest:
    if len(row)>=8 and row[2] in ('440100522026002010','440100522026002022'):
        artist='理查德·克莱德曼' if row[2].endswith('2010') else '波兰钢琴家 SZCZEPANIK PIOTR TOMASZ'
        add('Guangzhou MCT bureau',row[2],row[5],row[3],row[1],row[7],row[6],'1',artist,'http://wglj.gz.gov.cn/zwgk/xyxxsgs/xzxk/content/post_11165675.html','latest weekly table row; business type='+row[4])
# Hongshan current and historical concrete rows.
for sourcefile, permit in [('hongshan/historical_week_20261012.html','420111512026000176'),('hongshan/current_week_20261214_18.html','420111512026000228')]:
    for row in rows(sourcefile):
        if len(row)>=8 and row[3]==permit:
            title=row[4].replace('洪山区营业性演出准予许可决定-','').replace('武汉市营业性演出准予许可决定-','')
            add('Wuhan Hongshan approval bureau',row[3],title,row[0],row[5],row[6],row[7],'1','坂本龙一、久石让作品（标题所示）', 'https://www.hongshan.gov.cn/xxgk/jbxxgk/xk/xzxkjg/202612/t20261221_2899468.shtml' if 'current_week' in sourcefile else 'https://www.hongshan.gov.cn/zfbm/yzspj/fdzdgknr/xk/xzxkjg/202610/t20261012_2859513.shtml','cross-week same organizer/date/venue/title family; new record explicitly marked 变更' if permit.endswith('228') else 'historical original record')
# Xuhui scanned PDF: visually inspected rendered page; pypdf text extraction yielded one character.
add('Shanghai Xuhui district','徐文旅许[2026]0804号','福气儿脱口秀专场','杭州有氧气文化传媒有限责任公司','未明确（受理日期2026-10-22）','2026-11-05 至 2026-12-31（共13场：11/5,11/7,11/12,11/19,11/21,11/26,12/3,12/5,12/10,12/17,12/19,12/24,12/31）','古美路1520号 漕河泾印象城 L2-11D','13','黄骏杰、郁骏天、葛志远等11人','https://www.xuhui.gov.cn/zhengwu/gkxx/wbj/xhqwhlyj/zdgz/wlyw/2026/299/543254/ed633900455440239838eaa339974a41.pdf','scanned/image PDF; values transcribed by visual review; no OCR dependency installed')
fields=list(rec[0])
with (R/'records_sample.csv').open('w',encoding='utf-8-sig',newline='') as f:
    w=csv.DictWriter(f,fieldnames=fields); w.writeheader(); w.writerows(rec)
# comparison records; page-level exact hash repetitions and evidence-backed permit change.
comp=[
 {'source':'MCT national query','comparison':'landing/default results repeat','first':'same primary HTML response','second':'same SHA-256 for primary repeat and mirror; default result page HTTP 200','new':'none demonstrated','disappeared':'none demonstrated','changed':'none demonstrated','interpretation':'page bytes stable, no concrete query record; historical backend 500 documented in Chordins prior research'},
 {'source':'State Council national window','comparison':'captcha page repeat','first':'HTTP 200, captcha input present','second':'HTTP 200, same 12,888 bytes and SHA-256','new':'not queried','disappeared':'not queried','changed':'not queried','interpretation':'interactive captcha gate; no bypass attempted'},
 {'source':'Beijing','comparison':'current index repeat','first':'current index 20-row page','second':'same 17,441 bytes and SHA-256','new':'none in repeat','disappeared':'none in repeat','changed':'none in repeat','interpretation':'repeatable read; details and PDF present, but no timed poll/change feed tested'},
 {'source':'Guangzhou','comparison':'latest 2026-12-11..17 weekly table repeated + older archive pages','first':'36 data rows; SHA-256 abd2f64750cb290a62fefbc70ee7e737b2aacdef463c0f0b9f254a3d2f48b2a0','second':'same 36 rows and identical SHA-256','new':'none within repeat','disappeared':'none within repeat','changed':'none within repeat; separate newer permit rows include 变更 but no parent linkage proved','interpretation':'stable record table; archive is page/date based, not an updated_since cursor'},
 {'source':'Xuhui','comparison':'same official PDF repeated; detail article paths','first':'PDF HTTP 200, 83,787 bytes','second':'PDF HTTP 200, identical SHA-256; article URLs HTTP 404','new':'not tested','disappeared':'not tested','changed':'not established','interpretation':'single document repeat does not establish listing repeatability; image PDF has poor machine text extraction'},
 {'source':'Wuhan Hongshan','comparison':'2026-09/10 historical vs 2026-12/14..18 current','first':'permit 420111512026000176 original title, same organizer/date/venue','second':'permit 420111512026000228 explicitly says 变更; same organizer/date/venue and show-title family','new':'changed permit record 228 observed in later week','disappeared':'not evaluated; old page is archived, not a snapshot','changed':'yes, explicit change permit and title/date/venue correlation','interpretation':'change identification evidence, but no stable parent-event ID or deletion/cancellation semantics'}]
with (R/'change_comparison.csv').open('w',encoding='utf-8-sig',newline='') as f:
    w=csv.DictWriter(f,fieldnames=list(comp[0])); w.writeheader(); w.writerows(comp)
# Matrix status is intentionally conservative.
mat=[
 ['National MCT foreign-performance query','文化和旅游部','https://zwfw.mct.gov.cn/wycx/qgswyyxychd/ ; https://www.mct.gov.cn/preview/zwfw/wycx/qgswyyxychd/','public HTML + query route','ACCESS_FAILED','Landing pages HTTP 200, identical bytes; no concrete result; earlier documented query endpoint returned repeated HTTP 500','No sample','No','No','Prior tech note documents repeated 500 on encrypted query; do not retry'],
 ['State Council service window','国务院政务服务网（MCT window）','https://app.gjzwfw.gov.cn/jmopen/webapp/html5/swychd/index.html','public HTML; query form includes captcha','HUMAN_ACCESS_ONLY','Landing page repeat HTTP 200; captcha input and image present; no query submitted','No sample','No','No','Page labels window as MCT service; shared backend not proven'],
 ['Beijing approval results','北京市文化和旅游局','https://banshi.whlyj.beijing.gov.cn/cms/web/whj/index.jsp','HTML list, ?curPage=N, detail HTML, linked PDF','REPEATABLE_READ','Current index repeated identical SHA; historical page 100 and one detail/PDF read','Yes','Yes, exact matching bytes on repeated index','No','Change record observed, but this run did not establish before/after relationship'],
 ['Guangzhou weekly approval list','广州市文化广电旅游局','http://wglj.gz.gov.cn/zwgk/xyxxsgs/xzxk/index.html','HTML archive pages + weekly HTML table','REPEATABLE_READ','Latest index repeated identical SHA; linked latest weekly article repeated (36 data rows, identical SHA); older archive and prior dated article parsed','Yes','Yes, exact latest weekly table repeated byte-identically','No','Weekly list provides permit/date/object/item/address/time; no detail/PDF per row found'],
 ['Shanghai Xuhui approval decisions','上海市徐汇区文化和旅游局','https://www.xuhui.gov.cn/zhengwu/gkxx/wbj/xhqwhlyj/zdgz/wlyw/2026/299/543254/ed633900455440239838eaa339974a41.pdf','public PDF; detail page URLs tested separately','SAMPLE_VERIFIED','One specific approval PDF fetched twice byte-identically; two article detail URLs HTTP 404','Yes (PDF); machine text extraction poor','No (PDF repeat is insufficient by rule)','No','PDF is image-like; manual visual extraction worked; listing entry stability not verified'],
 ['Wuhan Hongshan weekly approval notices','武汉市洪山区行政审批局','https://www.hongshan.gov.cn/xxgk/jbxxgk/xk/','weekly HTML notices with historical archive URLs','INCREMENTAL_VERIFIED','Current week repeated identical SHA; historical week and current week parsed; matched an explicit later 变更 record','Yes','Yes, current page repeat identical SHA','Yes, explicit change record correlated across dates','No deletion/cancellation marker semantics or stable parent-event ID confirmed'],
]
with (R/'source_matrix.csv').open('w',encoding='utf-8-sig',newline='') as f:
    w=csv.writer(f); w.writerow(['source','authority','official_url','access_mode','status','repeat_and_access_result','specific_event_record','repeatable_read','incremental_or_change','limitations']); w.writerows(mat)
# Append corrected curl repeats to manifest without saving cookie-bearing headers.
mp=R/'request_manifest.json'; manifest=json.loads(mp.read_text())
for source,label,url,rel in [
 ('national_gjzw','current_captcha_repeat_corrected','https://app.gjzwfw.gov.cn/jmopen/webapp/html5/swychd/index.html','raw/national_gjzw/current_captcha_repeat.html'),
 ('xuhui','latest_pdf_0804_repeat','https://www.xuhui.gov.cn/zhengwu/gkxx/wbj/xhqwhlyj/zdgz/wlyw/2026/299/543254/ed633900455440239838eaa339974a41.pdf','raw/xuhui/latest_pdf_0804_repeat.pdf'),
 ('guangzhou','latest_week_20261211_17_repeat','http://wglj.gz.gov.cn/zwgk/xyxxsgs/xzxk/content/post_11165675.html','raw/guangzhou/latest_week_20261211_17_repeat.html')]:
    body=(R/rel).read_bytes(); manifest.append({'source':source,'label':label,'url':url,'requested_at_utc':'2026-12-24 (headers record server UTC time)','user_agent':'Chordins-M8-official-approval-validation/1.0 (+read-only; contact: research)','http_status':200,'content_type':'text/html; charset=UTF-8' if source=='national_gjzw' else 'application/pdf','bytes':len(body),'sha256':hashlib.sha256(body).hexdigest(),'file':rel,'complete':True,'error':''})
unique={ (x['source'],x['label']):x for x in manifest }; manifest=list(unique.values()); mp.write_text(json.dumps(manifest,ensure_ascii=False,indent=2))
# Create full hash inventory for raw responses and failure evidence, excluding header sidecars.
lines=[]
for p in sorted((R/'raw').rglob('*')):
    if p.is_file() and not p.name.endswith('.headers'):
        lines.append(f'{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.relative_to(R)}')
(R/'SHA256SUMS.txt').write_text('\n'.join(lines)+'\n')
print('samples',len(rec),'matrix',len(mat),'raw hash rows',len(lines))
