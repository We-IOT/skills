#!/usr/bin/env python3
# ============================================================================
# 05_graphics_example.py — 《冬日山脊线》实战图形脚本（作为模板范例）
#
# 用法：复制到项目里 `work/assets.py`，按需改标题/文案/数字/时间/坐标后运行：
#   python3 work/assets.py
# 依赖：work/build/schedule_actual.json（04_narration.py 产出）、项目根目录 map.jpg
# 产出：work/build/assets/*.png + work/build/assets_manifest.json
#
# 包含：片头左侧压暗层、标题块、导航数据卡、地图视频卡片背景+圆角遮罩、
#       5 张章节卡、5 个地点标签、走错路地图 PiP 卡+红标签、寺庙 PiP 卡+遮罩、
#       片尾径向压暗层+片尾卡（数据+署名）、48 句字幕（2 行/句，按 schedule_actual 定时）。
# 改版时优先复用 vlog_graphics.py 的 Graphics 类（tag/chapter_card/side_dim/radial_dim/
# build_subtitles），本文件保留了最初的过程式写法供对照。
# ============================================================================

from PIL import Image, ImageDraw, ImageFont, ImageFilter
import numpy as np, os, json, math
A='work/build/assets'; os.makedirs(A, exist_ok=True)
SONG='/System/Library/Fonts/Supplemental/Songti.ttc'
SANS='/System/Library/Fonts/Hiragino Sans GB.ttc'
AVENIR='/System/Library/Fonts/Avenir Next.ttc'
DIN='/System/Library/Fonts/Supplemental/DIN Alternate Bold.ttf'
_cache={}
def F(path, size, index=0):
    k=(path,size,index)
    if k not in _cache: _cache[k]=ImageFont.truetype(path,size,index=index)
    return _cache[k]
def sans(size,w6=False): return F(SANS,size,2 if w6 else 0)
def song(size,weight='black'): return F(SONG,size,{'black':0,'bold':1,'reg':6,'light':3}[weight])
def din(size): return F(DIN,size)
def avenir(size,weight='demi'): return F(AVENIR,size,{'demi':2,'med':5,'reg':7,'bold':0,'heavy':8}[weight])
CREAM=(250,245,234,255); GOLD=(230,194,132,255); WARM=(214,207,194,255); MUTED=(170,166,158,255)
DARK=(10,15,18,178); WHITE=(255,255,255,255); RED=(186,64,46,255)

def text_layer(size):
    return Image.new('RGBA', size, (0,0,0,0))
def add_text(img, xy, text, font, fill=CREAM, anchor='la', stroke=0, stroke_fill=(0,0,0,200), shadow=None, tracking=0, shadow_only=False):
    """shadow=(dx,dy,blur,alpha)"""
    overlay=text_layer(img.size)
    if shadow and not shadow_only:
        sh=text_layer(img.size); d=ImageDraw.Draw(sh)
        dx,dy,blur,alpha=shadow
        if tracking:
            draw_tracked(d, (xy[0]+dx, xy[1]+dy), text, font, (0,0,0,alpha), tracking, anchor=anchor[0], stroke=stroke, stroke_fill=(0,0,0,alpha))
        else:
            d.text((xy[0]+dx, xy[1]+dy), text, font=font, fill=(0,0,0,alpha), anchor=anchor, stroke_width=stroke, stroke_fill=(0,0,0,alpha))
        sh=sh.filter(ImageFilter.GaussianBlur(blur)); overlay=Image.alpha_composite(overlay, sh)
    d=ImageDraw.Draw(overlay)
    if shadow_only:
        col=(0,0,0,shadow[3])
        d.text(xy, text, font=font, fill=col, anchor=anchor, stroke_width=stroke, stroke_fill=col)
    elif tracking:
        draw_tracked(d, xy, text, font, fill, tracking, anchor=anchor[0], stroke=stroke, stroke_fill=stroke_fill)
    else:
        d.text(xy, text, font=font, fill=fill, anchor=anchor, stroke_width=stroke, stroke_fill=stroke_fill)
    img.alpha_composite(overlay)

def tracked_width(text, font, tracking):
    return sum(font.getlength(ch) for ch in text) + tracking*max(0,len(text)-1)
def draw_tracked(d, xy, text, font, fill, tracking=0, anchor='l', stroke=0, stroke_fill=None):
    total=tracked_width(text,font,tracking)
    x=xy[0] - (total/2 if anchor=='m' else total if anchor=='r' else 0)
    for ch in text:
        d.text((x,xy[1]), ch, font=font, fill=fill, stroke_width=stroke, stroke_fill=stroke_fill)
        x+=font.getlength(ch)+tracking

def shadow_card(size, box, radius, fill=DARK, outline=(255,255,255,42), accent=None, blur=18, shadow_alpha=120, pad_shadow=True, crop=True, outer=None):
    """Create RGBA of given size with rounded panel at box (x0,y0,x1,y1), soft shadow."""
    base=text_layer(size)
    if pad_shadow:
        sh=text_layer(size); d=ImageDraw.Draw(sh)
        x0,y0,x1,y1=box
        d.rounded_rectangle((x0+4,y0+10,x1+4,y1+14), radius=radius, fill=(0,0,0,shadow_alpha))
        sh=sh.filter(ImageFilter.GaussianBlur(blur)); base=Image.alpha_composite(base, sh)
    layer=text_layer(size); d=ImageDraw.Draw(layer)
    d.rounded_rectangle(box, radius=radius, fill=fill, outline=outline, width=2)
    if accent:
        ax,ay,ah,aw,acol=accent
        d.rounded_rectangle((ax,ay,ax+aw,ay+ah), radius=aw//2, fill=acol)
    base=Image.alpha_composite(base, layer)
    return base

def save(img, name):
    img.save(os.path.join(A,name)); return name
manifest=[]
def reg(name, x, y, t0, t1, fi=0.5, fo=0.5, z=10):
    manifest.append({'name':name,'x':x,'y':y,'t0':round(t0,3),'t1':round(t1,3),'fi':fi,'fo':fo,'z':z})

# ---------- A. opening dim gradient (full frame) ----------
W,H=1920,1080
x=np.linspace(0,1,W)
alpha_left=0.78*(1-np.clip((x-0.02)/0.62,0,1))**1.35 + 0.10
alpha_left=np.clip(alpha_left,0,0.88)
g=np.zeros((H,W,4),dtype=np.uint8); g[...,0:3]=4; g[...,3]=(alpha_left*255).astype(np.uint8)[None,:]
# slight bottom darkening too
save(Image.fromarray(g,'RGBA'),'open_dim.png')
reg('open_dim.png',0,0,0.9,20.4,0.9,0.8)

# ---------- B. title block ----------
TW,TH=1190,590
im=text_layer((TW,TH))
# overline
add_text(im,(0,6),'WINTER MOTORCYCLE & HIKING JOURNAL',avenir(23,'demi'),GOLD,tracking=4.2)
d=ImageDraw.Draw(im); d.line((0,52,74,52),fill=GOLD,width=3)
# main title tracked
add_text(im,(0,74),'冬日山脊线',song(148,'black'),CREAM,tracking=12,shadow=(0,5,14,150))
add_text(im,(6,262),'骑到山顶，走去紫山',song(50,'bold'),(244,231,205,255),tracking=3,shadow=(0,3,8,150))
d=ImageDraw.Draw(im); d.line((6,350,590,350),fill=(240,230,212,90),width=1)
add_text(im,(6,374),'河北 · 邯郸   ｜   焦窑小学 — 紫山   ｜   2026.12.26',sans(25,w6=False),(232,226,214,245),shadow=(0,2,5,160))
# little chip
d.rounded_rectangle((6,430,238,482),radius=26,fill=(15,20,22,150),outline=(255,255,255,45),width=1)
d.ellipse((26,447,42,463),fill=GOLD)
add_text(im,(54,443),'同行：黑妞',sans(24,w6=True),(248,242,230,255))
save(im,'title_block.png'); reg('title_block.png',108,250,1.35,9.25,0.9,0.8)

# ---------- C. stats card ----------
SW,SH=1120,500
im=shadow_card((SW,SH),(0,12,1108,488),radius=26,fill=(9,14,17,185),outline=(255,255,255,42),accent=(32,48,22,4,GOLD),blur=20,shadow_alpha=135)
add_text(im,(40,40),'导航数据',sans(24,w6=True),GOLD)
add_text(im,(158,42),'ROUTE SUMMARY',avenir(20,'demi'),(185,178,164,230),tracking=3)
add_text(im,(38,78),'20.9',din(150),CREAM,shadow=(0,4,10,140))
add_text(im,(372,162),'km',avenir(50,'demi'),GOLD)
add_text(im,(526,122),'从市区到紫山脚下',sans(28,w6=False),WARM)
add_text(im,(526,164),'全程约 1 小时 12 分 30 秒',sans(28,w6=False),WARM)
d=ImageDraw.Draw(im); d.line((40,240,1068,240),fill=(255,255,255,48),width=1)
cols=[('01:12:30','驾驶时长'),('17 km/h','平均速度'),('68 km/h','最高速度')]
for i,(val,lab) in enumerate(cols):
    x=40+i*350
    add_text(im,(x,268),val,din(62),CREAM)
    add_text(im,(x,340),lab,sans(23,w6=False),(185,180,170,245))
    if i>0: d.line((x-28,274,x-28,364),fill=(255,255,255,40),width=1)
d.line((40,402,1068,402),fill=(255,255,255,38),width=1)
add_text(im,(40,424),'丛台区广安路  →  紫山滑翔伞飞行营地接待处',sans(25,w6=False),(205,199,188,245))
add_text(im,(925,428),'高德地图',sans(21,w6=False),(160,155,146,240))
save(im,'stats_card.png'); reg('stats_card.png',104,330,11.15,20.15,0.75,0.65)

# ---------- D. background card for map video ----------
CW,CH=560,920
im=text_layer((CW,CH))
# shadow + panel
sh=text_layer((CW,CH)); d=ImageDraw.Draw(sh); d.rounded_rectangle((26,30,542,882),radius=34,fill=(0,0,0,140)); sh=sh.filter(ImageFilter.GaussianBlur(20)); im=Image.alpha_composite(im,sh)
panel=text_layer((CW,CH)); d=ImageDraw.Draw(panel); d.rounded_rectangle((26,26,534,882),radius=34,fill=(9,14,17,205),outline=(255,255,255,55),width=2); im=Image.alpha_composite(im,panel)
d=ImageDraw.Draw(im)
d.ellipse((44,58,58,72),fill=GOLD)
add_text(im,(70,50),'导航轨迹',sans(25,w6=True),CREAM)
add_text(im,(430,53),'LIVE ROUTE',avenir(17,'demi'),GOLD,tracking=2)
d.line((44,94,516,94),fill=(255,255,255,40),width=1)
add_text(im,(44,862),'邯郸市区  →  紫山滑翔伞飞行营地',sans(22,w6=False),WARM)
save(im,'map_card_bg.png')
# video geometry: video global (1358, 188) size 444x762; asset at (1304, 92) -> local (54,96); ends local y=858 close to bottom label 862, adjust label to 868 and panel height 900
# Let's regenerate with panel bottom 902 and asset at (1304,92) -> global bottom 994
CW,CH=560,940
im=text_layer((CW,CH))
sh=text_layer((CW,CH)); d=ImageDraw.Draw(sh); d.rounded_rectangle((26,30,542,912),radius=34,fill=(0,0,0,145)); sh=sh.filter(ImageFilter.GaussianBlur(20)); im=Image.alpha_composite(im,sh)
panel=text_layer((CW,CH)); d=ImageDraw.Draw(panel); d.rounded_rectangle((26,26,534,912),radius=34,fill=(9,14,17,208),outline=(255,255,255,55),width=2); im=Image.alpha_composite(im,panel)
d=ImageDraw.Draw(im); d.ellipse((44,58,58,72),fill=GOLD)
add_text(im,(70,50),'导航轨迹',sans(25,w6=True),CREAM); add_text(im,(430,53),'LIVE ROUTE',avenir(17,'demi'),GOLD,tracking=2)
d.line((44,94,516,94),fill=(255,255,255,40),width=1)
add_text(im,(44,868),'邯郸市区  →  紫山滑翔伞飞行营地',sans(22,w6=False),WARM)
save(im,'map_card_bg.png'); reg('map_card_bg.png',1304,92,2.45,17.75,0.6,0.6,z=15)
# map mask
mw,mh=444,762
mask=Image.new('L',(mw,mh),0); d=ImageDraw.Draw(mask); d.rounded_rectangle((0,0,mw-1,mh-1),radius=22,fill=255); mask.save(os.path.join(A,'map_mask.png'))

# ---------- E. chapter cards ----------
chapters=[
 ('ch1.png',25.9,30.05,'01','上山','从焦窑小学出发'),
 ('ch2.png',77.95,81.95,'02','山顶','西望紫山 · 北望群山'),
 ('ch3.png',122.7,126.8,'03','入谷','沿着西面小路，走向紫山'),
 ('ch4.png',170.0,173.75,'04','登顶','一鼓作气，站上山脊'),
 ('ch5.png',209.7,213.6,'05','归途','绕过山脊，回到原点'),
]
for name,t0,t1,num,title,sub in chapters:
    im=text_layer((680,230))
    d=ImageDraw.Draw(im)
    d.rectangle((22,62,26,208),fill=GOLD)
    add_text(im,(48,48),num,din(30),GOLD,tracking=1,shadow=(0,2,5,160))
    add_text(im,(98,52),'/ 05',avenir(20,'demi'),(220,210,194,210),tracking=2,shadow=(0,2,5,160))
    add_text(im,(46,84),title,song(62,'black'),CREAM,tracking=4,shadow=(0,3,9,180))
    add_text(im,(48,168),sub,sans(25,w6=False),(232,225,212,245),shadow=(0,2,5,170))
    save(im,name); reg(name,92,74,t0,t1,0.5,0.5,z=20)

# ---------- F. location tags ----------
def make_tag(name, icon, big, small, t0,t1, icon_font='din', width=None):
    # measure
    fi=sans(32,w6=True)
    fb=song(36,'bold') if big and any('\u4e00'<=c<='\u9fff' for c in big) else sans(34,w6=True)
    fs=sans(23,w6=False)
    wi=fi.getlength(icon); wb=fb.getlength(big); ws=fs.getlength(small)
    Wt=int(max(480, 40+wi+22+wb+20+2+20+ws+34)); Ht=84
    im=text_layer((Wt,Ht))
    sh=text_layer((Wt,Ht)); d=ImageDraw.Draw(sh); d.rounded_rectangle((6,14,Wt-8,Ht-8),radius=12,fill=(0,0,0,110)); sh=sh.filter(ImageFilter.GaussianBlur(10)); im=Image.alpha_composite(im,sh)
    layer=text_layer((Wt,Ht)); d=ImageDraw.Draw(layer); d.rounded_rectangle((2,8,Wt-6,Ht-10),radius=12,fill=(9,14,17,180),outline=(255,255,255,42),width=1); d.rectangle((2,20,6,Ht-22),fill=GOLD); im=Image.alpha_composite(im,layer)
    x=24
    add_text(im,(x,25),icon,fi,GOLD,shadow=(0,2,4,160)); x+=wi+24
    d=ImageDraw.Draw(im); d.line((x,26,x,62),fill=(255,255,255,65),width=1); x+=22
    add_text(im,(x,20),big,fb,CREAM,shadow=(0,2,4,160)); x+=wb+20
    add_text(im,(x,30),small,fs,WARM,shadow=(0,2,4,160))
    save(im,name); reg(name,104,804,t0,t1,0.45,0.45,z=25)
make_tag('tag_west.png','W ←','紫山','邯郸市区最高峰',80.25,84.4)
make_tag('tag_north.png','N ↑','北望','层峦叠嶂，远接天际',92.5,98.45)
make_tag('tag_height.png','约 100 m','垂直高度','这座小山，其实不高',105.62,109.55)
make_tag('tag_dog.png','●','黑妞','今日领队 · 一路跟随',113.15,117.5)
make_tag('tag_temple.png','寺','佛光禅寺','紫山山脚 · 松柏深处',215.0,228.1)

# ---------- G. wrong-turn map PiP ----------
CROP=(0,520,1120,1440) # 1120x920
mapim=Image.open('map.jpg').convert('RGB').crop(CROP)
MWt,MHt=420,345
mapr=mapim.resize((MWt,MHt),Image.LANCZOS).convert('RGBA')
# rounded alpha
m=Image.new('L',(MWt,MHt),0); ImageDraw.Draw(m).rounded_rectangle((0,0,MWt-1,MHt-1),radius=18,fill=255)
mapr.putalpha(m); save(mapr,'wrongturn_map.png')
# card bg asset, video pos 1376,246 => asset base 1330,166 => local 46,80
CW,CH=520,500
im=text_layer((CW,CH))
sh=text_layer((CW,CH)); d=ImageDraw.Draw(sh); d.rounded_rectangle((16,30,502,472),radius=28,fill=(0,0,0,150)); sh=sh.filter(ImageFilter.GaussianBlur(16)); im=Image.alpha_composite(im,sh)
layer=text_layer((CW,CH)); d=ImageDraw.Draw(layer); d.rounded_rectangle((16,26,502,472),radius=28,fill=(9,14,17,205),outline=(255,255,255,50),width=2); im=Image.alpha_composite(im,layer)
d=ImageDraw.Draw(im); d.ellipse((40,48,54,62),fill=RED)
add_text(im,(66,41),'导航轨迹',sans(23,w6=True),CREAM); add_text(im,(398,44),'20.9 km',din(20),GOLD)
d.line((40,78,478,78),fill=(255,255,255,38),width=1)
add_text(im,(46,436),'一个岔路口，我们多绕了一段。',sans(21,w6=False),WARM)
save(im,'wrongturn_bg.png')
# red tag
im=text_layer((340,78))
sh=text_layer((340,78)); d=ImageDraw.Draw(sh); d.rounded_rectangle((10,16,326,68),radius=26,fill=(0,0,0,120)); sh=sh.filter(ImageFilter.GaussianBlur(8)); im=Image.alpha_composite(im,sh)
layer=text_layer((340,78)); d=ImageDraw.Draw(layer); d.rounded_rectangle((6,8,322,64),radius=28,fill=(178,57,40,242),outline=(255,255,255,80),width=2); im=Image.alpha_composite(im,layer)
add_text(im,(174,17),'×  走错路 · 掉头',sans(30,w6=True),WHITE,anchor='ma',shadow=(0,2,4,150))
save(im,'tag_wrongturn.png')
# layouts: card at (1330,166), map at (1376,246), tag at (1390, 632)
reg('wrongturn_bg.png',1330,166,33.5,40.35,0.45,0.45,z=30)
reg('wrongturn_map.png',1376,246,33.55,40.3,0.45,0.45,z=31)
reg('tag_wrongturn.png',1390,650,36.05,40.15,0.35,0.4,z=32)

# ---------- H. temple PiP card ----------
# video 430x242 at (1366,590); card asset at (1328,526), local video (38,64), asset size 506x348
CW,CH=506,350
im=text_layer((CW,CH))
sh=text_layer((CW,CH)); d=ImageDraw.Draw(sh); d.rounded_rectangle((14,28,490,326),radius=24,fill=(0,0,0,150)); sh=sh.filter(ImageFilter.GaussianBlur(16)); im=Image.alpha_composite(im,sh)
layer=text_layer((CW,CH)); d=ImageDraw.Draw(layer); d.rounded_rectangle((14,24,490,326),radius=24,fill=(9,14,17,210),outline=(255,255,255,52),width=2); im=Image.alpha_composite(im,layer)
d=ImageDraw.Draw(im); d.ellipse((38,45,52,59),fill=GOLD)
add_text(im,(64,38),'佛光禅寺',sans(25,w6=True),CREAM); add_text(im,(382,42),'山脚 · 远景',sans(19,w6=False),WARM)
save(im,'temple_bg.png'); reg('temple_bg.png',1328,526,98.85,105.62,0.5,0.5,z=35)
mt=Image.new('L',(430,242),0); ImageDraw.Draw(mt).rounded_rectangle((0,0,429,241),radius=15,fill=255); mt.save(os.path.join(A,'temple_mask.png'))

# ---------- I. end card ----------
# dim overlay full frame: radial-ish darkening
Y,X=np.mgrid[0:H,0:W]
cx,cy=W/2,H/2
r=np.sqrt(((X-cx)/cx)**2+((Y-cy)/cy)**2)
a=np.clip(0.30+0.42*np.clip((r-0.25)/0.95,0,1)**1.3,0,0.78)
g=np.zeros((H,W,4),dtype=np.uint8); g[...,0:3]=4; g[...,3]=(a*255).astype(np.uint8); save(Image.fromarray(g,'RGBA'),'end_dim.png')
reg('end_dim.png',0,0,242.35,252.9,0.9,0.9,z=40)

EW,EH=1500,650
im=text_layer((EW,EH))
add_text(im,(EW//2,10),'WINTER RIDE  ·  2026.12.26',avenir(24,'demi'),GOLD,anchor='ma',tracking=5,shadow=(0,2,6,150))
add_text(im,(EW//2,58),'冬日山脊线',song(118,'black'),CREAM,anchor='ma',tracking=12,shadow=(0,5,16,165))
d=ImageDraw.Draw(im); d.line((EW//2-90,222,EW//2+90,222),fill=GOLD,width=2)
add_text(im,(EW//2,248),'河北 · 邯郸   ｜   焦窑小学 — 紫山   ｜   摩托骑行 + 徒步登顶',sans(28,w6=False),(236,229,216,250),anchor='ma',shadow=(0,2,6,160))
# stat blocks
stats=[('约 100 m','小山垂直高度'),('20.9 km','导航全程'),('黑妞','全程同行')]
for i,(v,l) in enumerate(stats):
    cx2=EW//2+(i-1)*330
    f=(sans(56,w6=True) if i==0 else din(60) if i==1 else song(54,'bold'))
    add_text(im,(cx2,342),v,f,CREAM,anchor='ma',shadow=(0,3,8,150))
    add_text(im,(cx2,420),l,sans(23,w6=False),WARM,anchor='ma',shadow=(0,2,5,150))
    if i>0:
        d.line((cx2-165,352,cx2-165,448),fill=(255,255,255,45),width=1)
add_text(im,(EW//2,498),'“下一次，再骑远一点。”',song(38,'bold'),(244,231,205,255),anchor='ma',tracking=2,shadow=(0,3,8,160))
add_text(im,(EW//2,596),'Music: “Deliberate Thought” & “Meditation Impromptu 01” — Kevin MacLeod (incompetech.com) · Licensed under CC BY 3.0',avenir(18,'reg'),(190,184,174,220),anchor='ma')
save(im,'end_text.png'); reg('end_text.png',210,200,242.7,251.55,0.9,1.1,z=45)

# ---------- J. subtitles ----------
subs=[None,
['2026年12月26日，星期六，邯郸，晴。'],
['冬天的风已经带了寒意','可阳光一落下来，人就坐不住了。'],
['导航说，从市区到紫山滑翔伞营地','20.9公里，要骑一个小时十二分钟。'],
['于是我跨上摩托，带上黑妞，出发。'],
['从焦窑小学门口拐上去，路一下子窄了。'],
['水泥路贴着山脊往上盘，坡陡，弯也多。'],
['骑了没多远，我们还是走错了路。'],
['前面越走越偏，只好掉头，重新回到岔口。'],
['这一次对了。山路一圈套着一圈，','像谁随手丢在山梁上的一条灰白色带子。'],
['冬天的山颜色很少：','天是透亮的蓝，草是干脆的黄，松柏是沉住的绿。'],
['摩托的影子被太阳拉得很长，安静地贴在路面上，','跟着我一起拐弯。'],
['风从耳边灌过去，','城市的动静，被一点一点甩在身后。'],
['不记得转了多少个弯，山顶到了。'],
['几根铁塔，一片水泥平台，几辆停在风里的车。'],
['黑妞先跳下来，蓝衣服在枯草里一晃一晃，','比我还要认得路。'],
['站在山顶，风一下子大了。'],
['往西看，是紫山，邯郸市区的最高峰。'],
['它离得并不远，山体宽厚，','山脊上那条浅色的土路，像一道从谷底一直写到山顶的线。'],
['往北，是一层接一层的小山，','颜色慢慢淡下去，融进灰蓝色的天边。'],
['山脚下，佛光禅寺的檐角藏在松柏之间，','不仔细看，几乎就要错过。'],
['这座小山其实不高，垂直高度也就一百来米。'],
['可站在这儿，整座城市忽然变得很远。'],
['黑妞在脚边转来转去，我忽然想：不如走过去。'],
['走到对面那座最高的山上，再走回来。'],
['说走就走。沿着西面的小路下到山谷，','脚下的碎石开始代替水泥路。'],
['枯草没过脚踝，松树一棵一棵立在坡上，','风穿过针叶，声音变得很轻。'],
['黑妞走在前面，蓝衣服在碎石间一跳一跳；','遇到陡的地方，它就回头等一等。'],
['到了谷底，紫山就在头顶。'],
['没有缓冲，也没有捷径，','只剩一条斜挂在坡上的山脊路。'],
['那就上吧。'],
['碎石松动，坡面又陡，走几步就要喘一口气。','有人拄着杖，有人手脚并用。'],
['黑妞穿着蓝衣服，在灰黄的坡上格外显眼，','像一面会移动的小旗子。'],
['它一会儿冲到前面，一会儿又折回来找我们，','尾巴一直没有停。'],
['一鼓作气，登上紫山。'],
['视野忽然变得开阔。站在山脊上回望，','刚才那座小山，已经变成远处一个不起眼的土包。'],
['沿着山脊一路向北，松林、枯草、蓝天，','轮流向后退去。'],
['太阳开始偏西，把人的影子拉得比人还长。'],
['再向东折，脚下的路慢慢变宽。'],
['我们竟然又绕回了那座小山。','山顶的风还在，铁架还在，像早上出发时一样。'],
['只是太阳，已经换了一个角度。'],
['黑妞跑过去闻了闻早上的脚印，又回头看我。'],
['下山的时候，摩托好一会儿才热起来，','风比上山时更凉。'],
['山脚的佛光禅寺，这时终于看得真切。','青砖，石阶，松柏，还有被斜阳照亮的屋檐。'],
['黑妞在台阶上跑上跑下，像是替今天画个句号。'],
['冬天爬山，其实没有想象中那么冷。'],
['只要太阳在，路在，','身边还有一个愿意跟着你跑的小家伙，就值得出发。'],
['黑妞，我们回家。'],
['下一次，再骑远一点。'],
]
assert len(subs)==49
# fix line 44 to match narration exactly
subs[44]=['黑妞在台阶上跑上跑下，像是替今天画一个句号。']
sched=json.load(open('work/build/schedule_actual.json'))
SW,SH=1920,200
font_sub=sans(48,w6=True)
sub_manifest=[]
for i in range(1,49):
    lines=subs[i]
    im=text_layer((SW,SH))
    # bottom-align block: last line bottom at y=164
    lh=66; bottom=166
    ys=[bottom-(len(lines)-1-k)*lh for k in range(len(lines))]
    for line,y in zip(lines,ys):
        add_text(im,(SW//2,y),line,font_sub,(255,253,247,255),anchor='md',stroke=3,stroke_fill=(12,12,12,215),shadow=(0,3,5,200))
    name=f'sub_{i:02d}.png'; save(im,name)
    v=sched['lines'][str(i)]
    t0=max(0,v['start']-0.06); t1=v['actual_end']+0.20 if 'actual_end' in v else v['end']+0.20
    # avoid overlap next line: next start - 0.05
    if i<48:
        ns=sched['lines'][str(i+1)]['start']-0.05
        t1=min(t1,ns)
    sub_manifest.append({'name':name,'x':0,'y':880,'t0':round(t0,3),'t1':round(t1,3),'fi':0.14,'fo':0.14,'z':100})
json.dump({'static':manifest,'subs':sub_manifest},open('work/build/assets_manifest.json','w'),ensure_ascii=False,indent=1)
print('assets',len(manifest),'subs',len(sub_manifest))
