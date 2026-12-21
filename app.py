"""Streamlit dashboard. Run from this repository's root directory."""
from html import escape
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from research.dashboard import ROOT, REPORTS, PAPERS, STATES, load, sources, subset, pairs, summary, series_results, state, lock_rates
from research.desk import Desk, BLUE, RED, MINT, MUTED

st.set_page_config(page_title="LPL 2026 · Mid Lane",page_icon="◈",layout="wide")
st.markdown('<style>'+(ROOT/'dashboard.css').read_text(encoding='utf8')+'</style>',unsafe_allow_html=True)


@st.cache_data(show_spinner=False)
def cached(version):
    return load()


if not all(v.is_file() for v in sources().values()):
    st.title("LPL 2026 Playoffs Analytics")
    english=st.toggle("EN / 中文",value=True)
    st.info("Local review mode · Authorized inputs are absent. See DATA_SOURCES.md for full replay." if english else "本地预览模式 · 未加载授权数据。完整复现见 DATA_SOURCES.md。")
    for key in ("Meta","Knight","System"):
        st.markdown((REPORTS/(key+("_EN.md" if english else "_CN.md"))).read_text(encoding="utf8"))
    st.stop()

data=cached(tuple(f.stat().st_mtime_ns for f in sources().values()))
m=data['mid']
with st.container(key='top'):
    a,b=st.columns([5,1],vertical_alignment='center')
    en=b.toggle('EN / 中文',key='language')
    ui=Desk(en,data['names'])
    t,L=ui.t,ui.label
    a.markdown('<div class="topline">'+t('赛事研究室　/　季后赛正赛　 ·　 08.29 — 09.13',
        'RESEARCH DESK　/　PLAYOFFS　 ·　 29 AUG — 13 SEP')+'</div>',unsafe_allow_html=True)

pages=t(['赛事总览','英雄优先级','选禁回放','中单对位','中野组合','选手比较','Knight 专题'],
        ['Overview','Champion priority','Draft explorer','Matchups','Mid + jungle','Players','Knight'])
with st.sidebar:
    st.markdown('<div class="brand"><span class="mark"></span>LANE REPORT</div><div class="tagline">LPL &nbsp; / &nbsp; 2026 PLAYOFFS</div>',unsafe_allow_html=True)
    st.divider()
    page=st.radio(t('研究导航','Research'),pages,index=st.session_state.get('last_page',0),
                  key='nav_en' if en else 'nav_cn',label_visibility='collapsed')
    idx=pages.index(page)
    st.session_state.last_page=idx
    st.divider()
    available=[p for p in PAPERS if (REPORTS/'phase25'/(p+('_EN.pdf' if en else '_CN.pdf'))).is_file()]
    if available:
        st.caption(t('研究资料 · 双语 PDF','STUDIES · BILINGUAL PDF'))
        paper=ui.select(t('报告','Study'),available,'paper',lambda name:pages[[1,2,4,6][PAPERS.index(name)]])
        filename=paper+('_EN.pdf' if en else '_CN.pdf')
        st.download_button(t('下载中文版 PDF','Download English PDF'),(REPORTS/'phase25'/filename).read_bytes(),
            file_name=filename,mime='application/pdf',key='paper_'+filename,on_click='ignore',width='stretch')
    st.caption(t('版本 26.17　·　客户端 16.17\n\n快照数据　/　不含资格赛','Patch 26.17　·　Client 16.17\n\nFrozen snapshot · Main bracket only'))

matchlog='game series number team color slot player champion against opponent jungle result DPM GPM KP_pct'
teams=sorted(m.team.unique())
labels={s:f"S{s:02d}　{r.team1} vs {r.team2}" for s,r in
        ((r.series,r) for r in series_results(data).itertuples())}


def header(cn,eng,desc,info):
    ui.hero(t(cn,eng),t(desc,info),idx)


def filters(frame,key,with_team=True):
    cols=st.columns(3 if with_team else 2)
    if with_team:
        with cols[0]:
            tm=ui.select(L('team'),[None]+teams,key+'_team')
    with cols[-2]:
        side=ui.select(L('color'),[None,'blue','red'],key+'_color')
    with cols[-1]:
        num=ui.select(L('number'),[None,1,2,3,4,5],key+'_num')
    return subset(frame,tm if with_team else None,side,num)


def guard(df):
    if df.empty:
        st.info(t('没有符合条件的记录。请放宽上方筛选条件。','No records here. Broaden the filters above.'))
        st.stop()


def overview():
    header('中路赛场全景','The playoff mid lane','从 12 场系列赛看英雄选择、全局 BP 与选手表现。','Explore champion choices, Fearless drafts and player performance across 12 series.')
    ui.metrics([(t('参赛队伍','Teams'),m.team.nunique()),(t('比赛局数','Games'),m.game.nunique()),
        (t('中单英雄','Mid champions'),m.champion.nunique()),(t('选禁动作','Draft actions'),f"{len(data['replay']):,}")])
    left,right=st.columns([1.16,1])
    with left,st.container(border=True):
        st.subheader(t('中单选用 · 前八名','Most played mids · Top eight'))
        st.caption(t('98 次中单选择　/　单位：局','98 mid selections · games played'))
        x=data['priority'].head(8)
        ui.bars(x.champion,x.n,[MINT]+[BLUE]*7,h=283)
    with right,st.container(border=True):
        st.subheader(t('第一轮选中单的比例','First-rotation mid picks'))
        st.caption(t('按系列赛局次统计　/　标签为选取次数与样本数','By game number · early picks / mid selections'))
        g=m.groupby('number').early.agg(['size','sum'])
        fig=go.Figure(go.Bar(x=g.index,y=g['sum']/g['size'],text=[f'{r["sum"]}/{r["size"]}' for _,r in g.iterrows()],
             textposition='outside',marker_color=[BLUE,MINT,RED,BLUE,BLUE],
             hovertemplate='G%{x} · %{y:.1%}<extra></extra>'))
        fig.update_yaxes(range=[0,.85],tickformat='.0%')
        fig.update_xaxes(tickvals=list(range(1,6)),ticktext=[f'G{i}' for i in range(1,6)],showgrid=False)
        ui.plot(fig,283)
    ui.note(t('第二局至第三局，第一轮中单选择从 15/24 降至 7/24。逐一移除任一系列赛后，降幅仍为 27.3 至 40.9 个百分点。','Early mid picks fell from 15/24 to 7/24. Omitting any one series leaves a 27.3–40.9 percentage point decline.'))
    with st.expander(t('地图选边与选取顺序','Map side and draft order')):
        st.caption(t('49 局里蓝方先选 16 次、红方先选 33 次。每局双方各占一行观察。','Blue had first selection in 16 games and red in 33. Each game contributes both teams.'))
        x=data['mid'].groupby(['color','slot']).agg(n=('game','size'),wins=('win','sum'),
            early=('early','sum'),later=('later','sum')).reset_index()
        ui.table(x,'color slot n wins early later','map_order')
    with st.expander(t('展开系列赛配对分析','Inspect paired series changes')):
        st.caption(t('变化为第三局减第二局。最后一列表示移除该场后其他 11 场的比例变化。','Change is G3 minus G2. The last column recomputes the rate gap over 11 retained series.'))
        ui.table(data['paired'],'series length g2 g3 delta omit_pp','paired')
    st.subheader(t('系列赛赛果','Series results'))
    tm=ui.select(L('team'),[None]+teams,'bracket_team')
    x=series_results(data)
    ui.table(x if not tm else x[(x.team1==tm)|(x.team2==tm)],'series date team1 score team2 winner','series',height=480)


def meta():
    header('英雄优先级','Champion priority','同一次选择，用不同时间点的可选次数作分母。','Compare opening availability with the options left at the realized mid lock.')
    a,b=st.columns(2)
    checkpoints={'open':t('中单锁定前','At mid lock'),'start':t('本局禁用前','Before bans'),
        'rotation':t('前六次禁用后','After six bans'),'fixed':t('排除摇摆英雄锁定','Exclude flex locks')}
    with a:
        check=ui.select(t('可用性口径','Availability checkpoint'),list(checkpoints),'checkpoint',checkpoints.get)
    with b:
        tier=ui.select(L('tier'),[None,'contested','regular','limited'],'tier')
    x=lock_rates(data,check)
    d=data['actions']
    for col,kind in [('ban_count','ban'),('all_picks','pick')]:
        x[col]=x.champion.map(d[d.action_kind==kind].champion.value_counts()).fillna(0).astype(int)
    x['mid_pct']=100*x.n/49
    if tier:
        x=x[x.tier==tier]
    if check=='fixed':
        st.caption(t('剔除本届跨位置的 4 个中单英雄及其 17 次锁定，保留 81 次决策。','Excludes 17 locks on four multi-role mids, leaving 81 decisions.'))
    with st.container(border=True):
        st.subheader(t('条件选择率 · 前八名','Conditional selection · Top eight'))
        st.caption(t('分子为中单选用次数，分母为该检查点仍可选择该英雄的队伍决策次数。','Mid selections divided by available team decisions at this checkpoint.'))
        top=x.head(8)
        ui.bars([f'{L(r.champion)}  {r.chosen}/{r.den}' for r in top.itertuples()],top.rate,suffix='%',h=55+32*len(top))
    st.caption(t('高争夺：中单出场 ≥5、使用人数 ≥4、全位置选禁率 ≥40%。常规：其余出场 ≥5 的英雄。按实际分路回看，无法确定禁用目标。','Contested requires ≥5 mid games, ≥4 users and ≥40% all-role presence. Regular means ≥5 other mid games. Ban targets are unknown.'))
    ui.table(x,'champion tier chosen den rate mid_pct all_picks ban_count presence users first_pick early later','priority')
    st.subheader(t('单英雄追踪 · 全赛事','Champion detail · full event'))
    ch=ui.select(L('champion'),sorted(m.champion.unique()),'meta_champ',index=sorted(m.champion.unique()).index('Ryze'))
    r=data['priority'].set_index('champion').loc[ch]
    ui.metrics([(checkpoints[k],f"{int(r.n)}/{int(r[k+'_n'])}") for k in ['start','rotation','open']])
    st.caption(t('逐场移除系列赛后的锁定时选择率范围','Leave-one-series-out lock rate range')+f'  {r.loo_min:.1%} – {r.loo_max:.1%}')
    ui.table(data['states'].query('champion==@ch'),'number prior ban taken open chosen','states')
    st.subheader(t('队伍偏好 · 独立筛选','Team preferences · independent filters'))
    y=filters(m,'pref')
    guard(y)
    ui.table(summary(y,['team','player','champion']).sort_values('n',ascending=False),'team player champion n wins wr DPM GPM KP_pct KP_n','preferences')


def draft():
    header('全局 BP 回放','Draft explorer','在每个动作发生前检查英雄状态。地图选边与选取顺序分别记录。','Inspect the pool before each action. Map side and selection order are separate.')
    a,b=st.columns([2,1])
    with a:
        sid=ui.select(L('series'),list(labels),'draft_series',labels.get)
    games=m[m.series==sid].groupby('number').game.first()
    with b:
        num=ui.select(L('number'),list(games.index),f'game_{sid}',lambda n:f'G{n}  ·  #{games[n]}')
    game=games[num]
    d=data['replay'].query('game==@game').sort_values('step')
    teams_now=m[m.game==game].sort_values('color')
    step=st.slider(t('动作前状态 · 重建顺序','Before action · reconstructed order'),1,20,key='step')
    r=d.iloc[step-1]
    states=state(r)
    ui.note(f"#{step:02d}　{r.team}　 /　{L('ban_action' if r.action=='ban' else 'pick')}　 {L(r.champion)}")
    for col,team in zip(st.columns(2),teams_now.itertuples()):
        with col,st.container(border=True):
            tint=BLUE if team.color=='blue' else RED
            st.markdown(f'<strong style="color:{tint}">{L(team.color)}　{team.team}</strong>　 ·　{L(team.slot)}',unsafe_allow_html=True)
            past=d[(d.team==team.team)&(d.step<step)]
            for kind in ['ban','pick']:
                names=[L(c) for c in past[past.action==kind].champion]
                st.caption(L('ban_action' if kind=='ban' else kind)+'　 /　'+(' · '.join(names) or '—'))
    ui.metrics([(L(k),len(v)) for k,v in states.items()])
    st.caption(t('94 个观察英雄。历史选用跨局延续，禁用只影响当局。队内顺序来自快照，跨队顺序为模型推定。','94 observed names. Only picks carry forward. Within-team lists are observed and cross-team order is modeled.'))
    tracked=ui.select(t('查询英雄状态','Track a champion'),[None]+sorted(data['names'].champion_name),'track',lambda x:L(x) if x else t('显示所有分组','Show all groups'))
    for k,v in states.items():
        if tracked and tracked not in v:
            continue
        with st.expander(f'{L(k)}  ·  {len(v)}',expanded=bool(tracked)):
            st.markdown(''.join(f'<span class="chip">{escape(L(c))}</span>' for c in ([tracked] if tracked else v)) or '—',unsafe_allow_html=True)
    st.subheader(t('完整选禁记录 · 含最终赛果','Complete draft · includes result'))
    st.caption('   /   '.join(f'{q.team} · {q.player} · {L(q.champion)} · {L(q.result)}' for q in teams_now.itertuples()))
    ui.table(d.rename(columns={'champion':'name'}),'game step phase team color slot action name','draft',height=420)
    st.link_button(t('核对选边来源 ↗','Verify map sides ↗'),teams_now.iloc[0].url)

def matrix(duo=False):
    if duo:
        header('中野组合','Mid + jungle','对比具体搭档与功能组合，查看伤害分配和样本量。','Inspect pair exposure, functional tags and damage distribution.')
        mode=ui.select(t('分析层级','Grouping'),['pair','tag'],'duo_mode',
            lambda v:t('具体英雄','Champion pairs') if v=='pair' else t('功能组合','Functional pairs'))
        if mode=='tag':
            x=data['functional']
            a,b=st.columns(2)
            with a:
                mt=ui.select(L('mid_tag'),[None]+sorted(x.mid_tag.unique()),'mt')
            with b:
                jt=ui.select(L('jg_tag2'),[None]+sorted(x.jg_tag2.unique()),'jt')
            if mt:
                x=x[x.mid_tag==mt]
            if jt:
                x=x[x.jg_tag2==jt]
            guard(x)
            ui.note(t('全赛事口径。功能标签可重叠，不能将各组局数相加。中野经济和伤害占比先在单局内相加，再跨局平均。','Event-wide. Tags overlap, so counts are not additive. Combined shares are summed per game before averaging.'))
            top=x.nlargest(8,'n')
            ui.bars([f'{L(r.mid_tag)} + {L(r.jg_tag2)}' for r in top.itertuples()],top.n,h=80+35*len(top))
            ui.table(x.sort_values('n',ascending=False),'mid_tag jg_tag2 n series_n wins early mid_first gold damage','functional')
            return
    else:
        header('中单对位','Mid matchups','行是本方英雄，列是对手。未筛选时，每局按两个方向各计一次。','Rows face columns. Each unfiltered game appears once from each perspective.')
    other='jungle' if duo else 'against'
    key='duo' if duo else 'match'
    frame=filters(m,key)
    guard(frame)
    x=pairs(frame,other)
    a,b=st.columns(2)
    with a:
        minimum=ui.select(t('最少出场次数','Minimum games'),[1,2,3,4],key+'_min')
    with b:
        metric=ui.select(t('矩阵指标','Matrix metric'),['n','wr']+(['pair_pct'] if duo else []),key+'_metric')
    x=x[x.n>=minimum]
    guard(x)
    ui.metrics([(t('组合数','Pairs'),len(x)),(t('队伍单局数','Team-games'),int(x.n.sum())),
                (t('仅出现一次','Singletons'),int((x.n==1).sum())),(t('最多出场','Largest sample'),int(x.n.max()))])
    st.caption(t('空白表示未出现或低于门槛。单个组合最多 4 局，胜率只描述样本，不能证明克制或协同。','Blank cells are unseen or below the threshold. At most four games per pair. Win rates cannot establish synergy or matchup strength.'))
    grid=x.pivot(index='champion',columns=other,values=metric)
    counts=x.pivot(index='champion',columns=other,values='n')
    fig=go.Figure(go.Heatmap(z=grid.values,x=list(map(L,grid.columns)),y=list(map(L,grid.index)),customdata=counts.values,
        xgap=2,ygap=2,zmin=0,zmax=4 if metric=='n' else 100,colorscale=[[0,'#254065'],[.5,'#146e78'],[1,'#11a090']],
        showscale=False,hoverongaps=False,texttemplate='%{z:.0f}' if metric=='n' or len(grid.columns)<=10 else None,
        textfont=dict(size=10,color='#f5ffff'),
        hovertemplate='%{y} / %{x}<br>'+L(metric)+' %{z:.1f} · n=%{customdata:.0f}<extra></extra>'))
    fig.update_yaxes(autorange='reversed',showgrid=False)
    fig.update_xaxes(tickangle=-55,showgrid=False)
    ui.plot(fig,max(240,len(grid)*25+112))
    st.subheader(t('查找具体比赛','Find games'))
    left,right=st.columns(2)
    with left:
        c=ui.select(L('champion'),[None]+sorted(x.champion.unique()),key+'_c')
    if c:
        x=x[x.champion==c]
    with right:
        o=ui.select(L(other),[None]+sorted(x[other].unique()),key+'_o')
    if o:
        x=x[x[other]==o]
    ui.table(x,'champion '+other+' n wins wr series_n'+(' pair_pct gap_pp' if duo else ''),key+'_pairs')
    ui.table(frame.merge(x[['champion',other]],on=['champion',other]).sort_values('game'),matchlog,key+'_games')


def players():
    header('选手比较','Player comparison','比较八名中单，并区分按人等权和按出场等权的均值。','Compare eight mids and see how weighting affects the benchmark.')
    f=filters(m,'players',False)
    guard(f)
    chosen=st.multiselect(t('选择选手（留空显示全部）','Players · empty shows all'),sorted(m.player.unique()),key='choose')
    if chosen:
        f=f[f.player.isin(chosen)]
    guard(f)
    x=summary(f,'player')
    metric=ui.select(t('比较指标','Compare by'),['DPM','GPM','CSPM','KP_pct','ratio','effective','KDA','wr'],'player_metric')
    y=x.dropna(subset=[metric]).sort_values(metric,ascending=False)
    if metric in ['DPM','GPM','CSPM','KP_pct','ratio']:
        ui.metrics([(t('出场等权','Appearance mean'),f'{f[metric].mean():.2f}'),
                    (t('选手等权','Equal-player mean'),f'{x[metric].mean():.2f}'),
                    (t('有效样本','Valid records'),f'{f[metric].count()} / {len(f)}')])
    if len(y):
        ui.bars([f'{r.player}  ·  {r.n}' for r in y.itertuples()],y[metric],
                [MINT if n=='Knight' else BLUE for n in y.player],h=80+len(y)*35)
    st.caption(t('标签为选手与出场数。零死亡时综合 KDA 留空，队伍零击杀时参团率留空。计算均值时排除缺失值。','Labels show player and games. Zero deaths leave KDA undefined. Zero team kills leave KP undefined. Means omit missing values.'))
    ui.table(x.sort_values(metric,ascending=False),'player n wins wr KDA DPM DPM_sd GPM CSPM KP_pct KP_n damage_pct gold_pct ratio pool effective','players')
    with st.expander(t('全赛会基准 · 不受筛选影响','Tournament references · unfiltered')):
        st.caption(t('统一基准伤害 = 选手平均伤害 / 本队平均伤害 × 赛事平均团队伤害。按每分钟计算，仅用于情境比较。','Common DPM = mean player DPM / mean team DPM × tournament mean team DPM. This is descriptive.'))
        z=data['players'].merge(data['peers'][['player','team_DPM','standard_DPM']],on='player')
        ui.table(z,'player n DPM team_DPM standard_DPM DPM_z DPM_pctile bits effective','context')


def knight():
    header('Knight　/　BLG','Knight　/　BLG','11 局比赛，3 场系列赛，2 位对手。逐局核对资源与伤害。','Eleven games, three series, two opponents. Compare output with resource share.')
    k=data['knight'].sort_values('game')
    if set(k.player_id)!={22}:
        raise ValueError('Knight ID mismatch')
    r=data['players'].set_index('player').loc['Knight']
    ui.metrics([(t('胜 – 负','W – L'),f'{int(r.wins)} – {int(r.losses)}'),('KDA',f'{r.KDA:.2f}'),
                (L('KP_pct'),f'{r.KP_pct:.2f}'),(L('effective'),f'{r.effective:.2f}')])
    ui.note(t('5 局红方均第一轮出中单，6 局蓝方均第二轮出中单。这里无法分离地图颜色与选取轮次的作用。','All five red games had early mid locks and all six blue games had late locks. These effects cannot be separated.'))
    a,b=st.columns(2)
    with a:
        sid=ui.select(L('series'),[None,3,9,12],'knight_sid',lambda s:labels[s] if s else L(None))
    with b:
        metric=ui.select(t('逐局指标','Game metric'),['DPM','GPM','CSPM','damage_pct','gold_pct','ratio','KP_pct'],'knight_metric')
    y=k if not sid else k[k.series==sid]
    st.caption(t('绿色为胜，橙色为负。顶部指标使用完整赛会样本。','Teal denotes wins and coral losses. Top metrics use the entire event.'))
    ui.bars([f'#{g.game}  {L(g.champion)}' for g in y.itertuples()],y[metric],[MINT if w else RED for w in y.win],h=75+len(y)*32)
    ui.table(y,'game series number color slot champion against jungle team_kills result GPM DPM KP_pct damage_pct gold_pct ratio jg_pct Bot_share','knight_log')
    st.subheader(t('表现分组 · 全赛事','Performance splits · all games'))
    dim=ui.select(t('分组维度','Split by'),['opponent','series','champion','color','slot','result','number','tags','jungle','duration','against'],'dimension')
    ui.table(summary(k,dim),dim+' n wins wr GPM CSPM DPM KP_pct ratio','knight_split')
    st.subheader(t('逐场移除系列赛','Leave one series out'))
    st.caption(t('对全部选手移除同一系列赛后重新排名。该范围衡量赛程敏感性，不是置信区间。','Ranks recomputed after removing the same series for all players. This is sensitivity, not a confidence interval.'))
    ui.table(data['sensitivity'],'omitted n DPM DPM_rank GPM_rank CSPM_rank KP_rank','knight_sensitivity')
    from research.desk45 import panel
    panel(t,en,y.game.tolist())
    with st.expander(t('早期复盘优先级 · 历史记录','Original VOD review priorities')):
        st.write(t('对照两局奥莉安娜的参团分母。','Compare the team kill denominators in the two Orianna games.'))
        ui.table(data['vod_queue'],'priority game series number champion opponent against jungle rank_gap','vod')


[overview,meta,draft,lambda:matrix(False),lambda:matrix(True),players,knight][idx]()
with st.expander(t('研究精选 · 下载报告','Portfolio · Research downloads')):
    st.caption(t('完整赛事样本，独立于当前筛选。录像约数保留原样。','Full tournament sample, independent of filters. Rounded readings retain their original precision.'))
    for col, doc, title in zip(st.columns(4), ('Brief','Knight','Meta','System'),
            t(['一页摘要','选手复盘','无畏征召','系统架构'],['Brief','Knight','Fearless','System'])):
        edition = doc + ('_EN.pdf' if en else '_CN.pdf')
        file = REPORTS/'portfolio'/edition
        if file.is_file():
            col.download_button(title+' · PDF',file.read_bytes(),file_name=edition,
                                mime='application/pdf',key='portfolio_'+edition,on_click='ignore')
        else:
            col.caption(t('仅授权版','Private edition')+' · '+title)
with st.expander(t('口径、来源与限制','Methods, sources and limitations')):
    st.write(t('正赛样本覆盖 8 队、12 场系列赛、49 局。对位按最终分路，选取时机按重建顺序。地图颜色来自 RiftWise 的交叉核对。没有赛事专用禁用名单，不能断言完整合法英雄池。缺失的 10 和 15 分钟差值不予估算。',
        'Eight teams, 12 series, 49 games. Roles are final assignments and action order is modeled. RiftWise supplies cross-checked sides. No tournament disable list or complete 10/15-minute telemetry is available.'))
    st.write(t('DPM、GPM 与补刀按单局分钟数计算后平均。份额比逐局用伤害占比除以经济占比。有效英雄池为 2 的香农熵次方。团队零击杀时参团率为空。',
        'DPM, GPM and CS/min are game rates averaged across appearances. Ratio is game damage share divided by gold share. Effective pool is 2 raised to Shannon entropy in bits. Zero team kills leave participation undefined.'))
    st.markdown('[PEM.LOL](https://pem.lol/lpl/2026/split-3/matches)　·　[RiftWise](https://riftwise.gg/tournament/lpl-2026-grand-finals)　·　[Riot Data Dragon](https://developer.riotgames.com/docs/lol)')
