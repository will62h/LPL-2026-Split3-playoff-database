"""Bilingual view utilities. Widgets use stable keys and data IDs."""
import base64
from html import escape
import streamlit as st
import pandas as pd
import plotly.graph_objects as go
from research.dashboard import export

MINT,BLUE,RED,MUTED='#46DCC5','#83ABFF','#FF927E','#9AAFCB'
TERMS = {
 'series':'Series|系列赛','date':'Date|日期','team1':'Team A|队伍 A','team2':'Team B|队伍 B','winner':'Winner|胜方','score':'Score|比分',
 'game':'Game ID|比赛编号','number':'Game in series|局次','team':'Team|队伍','player':'Mid|中单选手','champion':'Mid champion|中单英雄',
 'color':'Map side|地图选边','slot':'Draft order|选取顺序','step':'Action|动作序号','phase':'Phase|阶段','action':'Type|类型','name':'Champion|英雄',
 'opponent':'Opponent|对位选手','against':'Opposing mid|对位英雄','jungle':'Jungle champion|打野英雄','jungler':'Jungler|打野选手',
 'result':'Result|赛果','n':'Games|局数','wins':'Wins|胜局','losses':'Losses|负局','wr':'Win %|胜率 %','pool':'Unique picks|英雄数',
 'DPM':'DPM|每分钟伤害','GPM':'GPM|每分钟经济','CSPM':'CS/min|每分钟补刀','damage_pct':'Damage %|伤害占比 %','gold_pct':'Gold %|经济占比 %',
 'KP_pct':'KP %|参团率 %','KP_n':'Valid KP|参团有效局数','ratio':'Damage / gold share|伤害经济份额比','effective':'Effective pool|有效英雄池',
 'tier':'Priority|优先级','presence':'Presence %|全位置选禁率 %','users':'Users|使用人数','first_pick':'First picks|首抢数',
 'early':'First rotation|第一轮次数','later':'After rival|晚于对手次数','rate':'Pick / available %|条件选择率 %','chosen':'Mid picks|中单选取','den':'Opportunities|可选决策数',
 'prior':'Previous games|历史排除','ban':'Current bans|当局禁用','taken':'Already picked|先前选走','open':'Available|仍可选',
 'pair_pct':'Combined damage %|合计伤害占比 %','gap_pp':'Mid − jungle (pp)|中野伤害差（百分点）',
 'mid_tag':'Mid function|中单功能','jg_tag2':'Jungle function|打野功能','series_n':'Series count|系列赛数','mid_first':'Mid before jungle|中单先于打野',
 'gold':'Duo gold %|中野经济占比 %','damage':'Duo damage %|中野伤害占比 %','standard_DPM':'Common DPM|统一基准伤害','team_DPM':'Team DPM|团队每分钟伤害',
 'blue':'Blue|蓝方','red':'Red|红方','F':'First selection|先选','S':'Second selection|后选','W':'Win|胜','L':'Loss|负',
 'contested':'Contested|高争夺','regular':'Regular|常规','limited':'Limited|样本有限','pick':'Pick|选用','ban_action':'Ban|禁用',
 'fearless':'Prior picks|历史选用','banned':'Banned|本局已禁','selected':'Picked|本局已选','eligible':'Available|当前可选',
 'omitted':'Series omitted|移除系列赛','DPM_rank':'DPM rank|伤害排名','GPM_rank':'GPM rank|经济排名','KP_rank':'KP rank|参团排名','CSPM_rank':'CS/min rank|补刀排名',
 'priority':'Review priority|复盘优先级','rank_gap':'Absolute rank gap|绝对分位差','kills':'Kills|击杀','deaths':'Deaths|死亡','assists':'Assists|助攻',
 'minutes':'Minutes|分钟','control':'Control|控制','scaling':'Scaling|成长','mobility':'Mobility|机动','burst':'Burst|爆发','frontline':'Frontline|前排',
 'engage':'Engage|开团','roaming':'Roaming|游走','poke':'Poke|消耗','assassin':'Assassin|刺客','utility':'Utility|功能','skirmisher':'Skirmisher|小规模团战','unreviewed':'Unclassified|未分类',
 'previous':'Previous result|前局结果','win':'After win|胜后','loss':'After loss|负后','opening':'Opener|首局',
 'g2':'Game 2|第二局','g3':'Game 3|第三局','length':'Series length|系列赛长度','delta':'Change|变化','omit_pp':'Omit change (pp)|删除后变化（百分点）',
 'bits':'Entropy (bits)|熵（比特）','DPM_sd':'DPM SD|伤害标准差','DPM_z':'DPM z-score|伤害标准分','DPM_pctile':'DPM percentile|伤害百分位',
 'ban_count':'All-role bans|全位置禁用数','all_picks':'All-role picks|全位置选用数','mid_pct':'Mid pick %|中单选用率 %',
 'duration':'Duration|游戏时长','under 30':'Under 30 min|不足30分钟','30+':'30+ min|至少30分钟','team_kills':'Team kills|队伍击杀',
 'jg_pct':'Jungle damage %|打野伤害占比 %','Bot_share':'Bot damage %|下路伤害占比 %','tags':'Functions|功能组合',
 'phase_name':'Phase|阶段','role':'Final role|最终位置','Top':'Top|上路','Jungle':'Jungle|打野','Mid':'Mid|中路','Bot':'Bot|下路','Support':'Support|辅助',
 'mean':'Mean|均值','count':'Count|次数','outcome':'Outcome|赛果'
}


def svg():
    shapes = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 320 190">'
    shapes += '<defs><pattern id="p" width="14" height="14" patternUnits="userSpaceOnUse"><circle cx="2" cy="2" r="1" fill="#608599"/></pattern></defs><rect width="320" height="190" fill="url(#p)" opacity=".4"/>'
    for y in [105,97,89]:
        shapes+=f'<path d="M39 {y}l123 -78 123 78 -123 78z" fill="#132c42" stroke="#32617a"/>'
    shapes+='<g fill="none" stroke-linejoin="round"><path d="M69 89L162 30 256 89 162 149z" stroke="#436783" stroke-width="4"/><path d="M84 60L130 90 171 86 230 124" stroke="#27678a" stroke-width="12"/><path d="M70 89H255" stroke="#5de6d4" stroke-width="4"/>'
    for x,y in [(97,88),(134,88),(191,88),(225,88),(114,60),(209,60),(114,118),(209,118),(162,30),(162,149)]:
        shapes+=f'<circle cx="{x}" cy="{y}" r="4" fill="#101e30" stroke="{"#76afff" if x<162 else "#ff947c"}" stroke-width="2"/>'
    for x,col in [(69,'#78baff'),(256,'#ff947c'),(162,MINT)]:
        shapes+=f'<circle cx="{x}" cy="89" r="20" fill="{col}" opacity=".15"/><path d="M{x} 74l12 15 -12 15 -12 -15z" fill="#14283b" stroke="{col}" stroke-width="2"/><circle cx="{x}" cy="89" r="5" fill="{col}"/>'
    return base64.b64encode((shapes+'</g></svg>').encode()).decode()


class Desk:
    def __init__(self,en,names):
        self.en=en
        self.names={} if en else names.set_index('champion_name').zh.to_dict()

    def t(self,cn,en):
        return en if self.en else cn

    def label(self,value):
        if value is None:
            return self.t('全部','All')
        if value in TERMS:
            return TERMS[value].split('|')[0 if self.en else 1]
        return self.names.get(value,str(value))

    def hero(self,title,desc,idx):
        st.markdown(f"""<div class="hero"><div class="art" style="background-image:url(data:image/svg+xml;base64,{svg()})"></div>
<div class="words"><div class="tagline teal">LPL &nbsp; / &nbsp; SPLIT 3 &nbsp; · &nbsp; 2026 &nbsp; &nbsp; / &nbsp; &nbsp; 0{idx+1}</div>
<h1>{escape(title)}</h1><div class="desc">{escape(desc)}</div></div></div>""",unsafe_allow_html=True)

    def note(self,s):
        st.markdown(f'<div class="focus">{escape(s)}</div>',unsafe_allow_html=True)

    def metrics(self,items,key='main'):
        with st.container(key='stats_'+key):
            for c,(label,value) in zip(st.columns(len(items)),items):
                c.metric(label,value)

    def select(self,label,options,key,fmt=None,index=0):
        return st.selectbox(label,options,format_func=fmt or self.label,key=key,index=index)

    def table(self,df,fields,key,labels=None,height=338):
        frame=df[fields.split()].copy()
        for col in frame.columns:
            if col in ['champion','against','jungle','color','slot','tier','result','mid_tag','jg_tag2','previous','role','name','duration']:
                frame[col]=frame[col].map(self.label)
            elif col=='action':
                frame[col]=frame[col].map(lambda a:self.label('ban_action' if a=='ban' else a))
            elif col=='tags':
                frame[col]=frame[col].map(lambda v:' / '.join(map(self.label,v.split('|'))))
        frame=frame.rename(columns={c:(labels or {}).get(c,self.label(c)) for c in frame})
        st.dataframe(frame.round(2),hide_index=True,height=min(height,39+len(frame)*35),width='stretch')
        st.download_button(self.t('导出当前表格','Export table')+' · CSV',export(frame),file_name=key+'.csv',
                           mime='text/csv',key='csv_'+key,on_click='ignore')

    def plot(self,fig,h=330):
        fig.update_layout(height=h,margin=dict(l=1,r=14,t=16,b=2),paper_bgcolor='rgba(0,0,0,0)',
            plot_bgcolor='rgba(0,0,0,0)',font=dict(color='#c6d5e7',size=12),dragmode=False,
            legend=dict(orientation='h',y=1.04,x=0,yanchor='bottom'),hoverlabel=dict(bgcolor='#122239'))
        fig.update_xaxes(automargin=True,gridcolor='#29384c',zeroline=False,fixedrange=True)
        fig.update_yaxes(automargin=True,gridcolor='#29384c',zeroline=False,fixedrange=True)
        st.plotly_chart(fig,width='stretch',theme=None,config={'displayModeBar':False,'scrollZoom':False})

    def bars(self,labels,values,colors=MINT,suffix='',h=325):
        names=[self.label(x) for x in labels]
        fig=go.Figure(go.Bar(x=list(values),y=names,orientation='h',marker_color=colors,
            text=[f'{v:.2f}'.rstrip('0').rstrip('.')+suffix for v in values],textposition='outside',
            textfont=dict(color='#eff6ff',size=12),cliponaxis=False,hovertemplate='%{y} · %{text}<extra></extra>'))
        fig.update_layout(bargap=.4)
        fig.update_yaxes(autorange='reversed',showgrid=False,type='category')
        fig.update_xaxes(range=[0,max(max(values),1)*1.33],showticklabels=False)
        self.plot(fig,h)
