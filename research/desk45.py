"""Knight late-game and camera evidence panel."""
import os
import streamlit as st
import pandas as pd
from research.phase45 import OUT, evidence, database


def panel(t,en,games):
    st.subheader(t('对线与中期复盘','Lane and midgame review'))
    sql=os.getenv('LPL_USE_MYSQL')=='1'
    if sql:
        try:
            c,e=database()
        except Exception:
            st.error(t('MySQL 连接或数据校验失败。未展示未核实数据。','MySQL connection or validation failed. No unchecked records shown.'))
            return
    else:
        c,e=evidence()
    c=c[c.game.isin(games)].copy()
    e=e[e.game.isin(games)].copy()
    st.caption(('MySQL' if sql else t('本地核验表','Local evidence'))+' · '+t(
        '跟随系列赛筛选。差值为 Knight 减对方中单。K 为转播缩写。经验值不可见。',
        'Uses the series filter. Gaps are Knight minus opposing mid. K indicates broadcast rounding. XP unavailable.'))
    labels=dict(integer=t('整数显示','Integer HUD'),rounded=t('千位缩写','Rounded HUD'),
                ended=t('已结束','Game ended'),combat=t('团战遮挡','Combat overlay'),replay=t('回放遮挡','Replay'))
    c['csd']=(c.knight_cs-c.other_cs).astype('Int64')
    c['quality']=c.quality.map(labels)
    c['minute_mark']=c.minute_mark.astype(str)+':00'
    cols=['game','minute_mark','hud','csd','knight_cs','other_cs','quality','link']
    names=t(['局号','时钟','经济差','补刀差','本人补刀','对位补刀','证据','录像'],
            ['Game','Clock','Gold gap','CS gap','Own CS','Rival CS','Evidence','VOD'])
    visible=c[cols].copy()
    visible.columns=names
    link=st.column_config.LinkColumn(display_text=t('回看','Replay'))
    st.dataframe(visible,hide_index=True,width='stretch',column_config={names[-1]:link},height=320)
    choices=sorted(e.game.unique().tolist())
    game=st.selectbox(t('选择复盘局号','Review game'),choices,key='review45_game')
    part=e[e.game==game]
    events=part[['game_clock','en' if en else 'zh','link']].copy()
    events.columns=t(['时钟','画面观察','录像'],['Clock','Observation','VOD'])
    st.dataframe(events,hide_index=True,width='stretch',column_config={events.columns[-1]:link,
                 events.columns[1]:st.column_config.TextColumn(width='large')},row_height=64)
    st.caption(t('定点观察不能还原全部兵线。镜头外的打野干预保持未知。','Selected frames cannot reconstruct every wave. Off-camera interventions remain unknown.'))
    a,b=st.columns(2)
    a.download_button(t('下载检查点 CSV','Download checkpoints CSV'),visible.to_csv(index=False).encode('utf-8-sig'),'knight45.csv',key='csv45')
    pdf=OUT/('Tactics_EN.pdf' if en else 'Tactics_CN.pdf')
    if pdf.is_file():
        b.download_button(t('下载战术报告 PDF','Download tactics PDF'),pdf.read_bytes(),pdf.name,'application/pdf',key='pdf45')
