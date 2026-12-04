"""Export labeled figures from the Milestone 3 analysis tables."""
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.ticker import PercentFormatter
from matplotlib.lines import Line2D
import numpy as np

INK = '#172c42'
MUTED = '#47596b'
BLUE = '#266391'
TEAL = '#177e76'
ORANGE = '#a64c21'
ROLE_LABELS = {
    'ai product manager':'AI product manager', 'ai research scientist':'AI research scientist',
    'data / bi analyst':'Data / BI analyst', 'data engineer':'Data engineer',
    'data scientist':'Data scientist', 'ml / ai engineer':'ML / AI engineer',
}
SKILL_LABELS = {'llm':'LLMs','generative ai':'Generative AI','mlops':'MLOps','sql':'SQL',
                'aws':'AWS','gcp':'GCP','rag':'RAG','power bi':'Power BI','pytorch':'PyTorch'}


def label_metro(name):
    city, _, region = name.partition(',')
    return f"{city.split('-')[0]}, {region.strip().split('-')[0]}"


def frame(title, subtitle, note, size=(11, 6), left=.25, right=.94, bottom=.17):
    figure, axis = plt.subplots(figsize=size)
    figure.subplots_adjust(left=left,right=right,top=.80,bottom=bottom)
    figure.text(.04,.95,title,fontsize=19,fontweight='bold',color=INK,va='top')
    figure.text(.04,.887,subtitle,fontsize=10.5,color=MUTED,va='top')
    figure.text(.04,.035,note,fontsize=9,color=MUTED,va='bottom',linespacing=1.5)
    axis.spines[['top','right','left']].set_visible(False)
    axis.spines['bottom'].set_color('#9bacba')
    axis.tick_params(length=0,labelcolor=INK)
    axis.grid(axis='x',alpha=.18)
    axis.set_axisbelow(True)
    return figure, axis


def metro_volume(results):
    rows = results['q1_metro_counts'].head(10).iloc[::-1]
    fig, ax = frame('Where this sample places the most ads',
                    'Ten metro areas with the most ad groups linked to a location in a queried state',
                    'Each ad can count once per metro. The comparison removes each metro’s most common named employer.\n'
                    'Source: Headcount Labs, Nov. 2026 snapshot. Counts describe this title-capped sample.')
    y = np.arange(len(rows))
    ax.barh(y,rows.ad_groups,color='#c9dce9',height=.66,label='Baseline sample')
    ax.barh(y,rows.after_removing_leading_employer,color=BLUE,height=.32,label='Remove metro’s leading employer')
    ax.scatter(rows.without_explicit_remote,y,marker='D',s=27,color=INK,label='Exclude explicit remote evidence',zorder=4)
    ax.set_yticks(y,rows.metro_name.map(label_metro))
    ax.set_xlabel('Distinct source-linked ad groups')
    ax.set_xlim(0,rows.ad_groups.max()*1.16)
    for yy,value in zip(y,rows.ad_groups):
        ax.text(value+7,yy,str(value),va='center',fontsize=9,color=INK)
    ax.legend(loc='lower right',frameon=True,fontsize=9)
    return fig


def metro_intensity(results):
    data = results['q1_metro_soc_intensity']
    rows = data.loc[data.meets_display_floor & data.bls_soc.eq('15-2051')].head(10).iloc[::-1]
    fig, ax = frame('Sample ad counts relative to BLS employment',
                    'BLS SOC 15-2051 benchmark, which includes three project role mappings',
                    'Each displayed cell has at least 15 ad groups. BLS employment covers the whole metro, while ad locations\n'
                    'must include a queried state. Read the ratio as a sample metric. Sources: Headcount Labs and BLS OEWS.')
    y = np.arange(len(rows))
    ax.hlines(y,rows.without_explicit_remote_per_1000,rows.ad_groups_per_1000_workers,color='#a4b8c9',lw=2)
    ax.scatter(rows.ad_groups_per_1000_workers,y,color=BLUE,s=48,label='Baseline sample',zorder=3)
    ax.scatter(rows.without_explicit_remote_per_1000,y,facecolors='white',edgecolors=BLUE,s=45,
               label='Exclude explicit remote evidence',zorder=4)
    ax.set_yticks(y,rows.metro_name.map(label_metro))
    ax.set_xlabel('Sample ad groups per 1,000 BLS workers')
    if len(rows):
        ax.set_xlim(0,rows.ad_groups_per_1000_workers.max()*1.24)
        for yy,value,n in zip(y,rows.ad_groups_per_1000_workers,rows.ad_groups):
            ax.annotate(f'n={n}',(value,yy),xytext=(10,0),textcoords='offset points',va='center',fontsize=9)
    ax.legend(loc='lower right',frameon=True,fontsize=9)
    return fig


def pay_by_role(results):
    rows = results['q2_pay_by_role'].sort_values('median_gap_pct')
    note = ('Dots show medians and lines show the middle half of ad–metro gaps (25th to 75th percentiles).\n'
            'BLS wages are for employed workers. Sources: Headcount Labs, Nov. 2026, and BLS May 2025 OEWS.')
    fig, ax = frame('Advertised pay compared with matched BLS wages',
                    'Eligible annual USD ranges in the sampled-state metro footprint',note,left=.29,size=(11.5,6))
    for y,row in enumerate(rows.itertuples()):
        color = TEAL if row.occupation_mapping == 'direct' else BLUE
        ax.hlines(y,row.gap_pct_p25,row.gap_pct_p75,color=color,linewidth=3,alpha=.65)
        ax.scatter(row.median_gap_pct,y,color=color,s=65,zorder=3)
    y = np.arange(len(rows))
    ax.set_yticks(y,[f'{ROLE_LABELS[r.role]}\n{r.comparison_rows} rows · {r.distinct_ads} ads' for r in rows.itertuples()])
    ax.axvline(0,color=INK,lw=1,linestyle='--')
    ax.xaxis.set_major_formatter(PercentFormatter(100))
    ax.set_xlabel('Advertised range midpoint relative to the matched BLS annual median')
    ax.legend(handles=[Line2D([],[],marker='o',ls='',color=TEAL,label='Direct title mapping'),
                       Line2D([],[],marker='o',ls='',color=BLUE,label='Proxy occupation mapping')],
              loc='lower right',frameon=True,fontsize=9)
    return fig


def pay_sensitivity(results):
    data = results['q2_pay_sensitivity']
    original = results['q2_pay_by_role'].sort_values('median_gap_pct')
    fig, ax = frame('How pay gaps change under alternative counting rules',
                    'Percent difference from BLS median, summarized within each role',
                    'One vote per ad first takes its median across metros. The employer check removes the largest named employer\n'
                    'within each role, defined by distinct eligible ads. Sources: Headcount Labs and BLS OEWS.',left=.29)
    y = np.arange(len(original))
    ax.scatter(original.median_gap_pct,y,color=BLUE,marker='o',s=55,label='One vote per ad–metro')
    for label,marker,color in [('One vote per ad','D',TEAL),
                               ('One vote per ad, leading employer removed','x',ORANGE)]:
        values = data.loc[data.variant.eq(label)].set_index('role').reindex(original.role)
        ax.scatter(values.median_gap_pct,y,marker=marker,color=color,s=54,label=label)
    ax.set_yticks(y,original.role.map(ROLE_LABELS))
    ax.set_ylim(-1.45,len(y)-.37)
    ax.axvline(0,color=INK,lw=1,linestyle='--')
    ax.xaxis.set_major_formatter(PercentFormatter(100))
    ax.set_xlabel('Median percent gap from matched BLS wage')
    ax.legend(loc='lower right',frameon=True,fontsize=9)
    return fig


def skill_heatmap(results):
    skills = results['q3_skill_mentions']
    core = ['python','sql','aws','azure','spark','pytorch','kubernetes','llm','generative ai','mlops']
    roles = list(ROLE_LABELS)
    grid = skills.pivot(index='skill',columns='role',values='mention_pct').reindex(index=core,columns=roles)
    alias = skills.pivot(index='skill',columns='role',values='onet_alias_match').reindex(index=core,columns=roles)
    denominators = skills.drop_duplicates('role').set_index('role').ads_in_role
    fig, ax = frame('Skill mentions by role and O*NET software matches',
                    'Each percentage is the share of source-linked ad groups in that role with a dictionary mention',
                    '• indicates a matching alias among software examples for the mapped O*NET occupation.\n'
                    'An unmarked cell can reflect the choice of dictionary, reference file or mapped occupation. Sources: Headcount Labs and O*NET 31.0.',
                    left=.14,right=.87,bottom=.21,size=(12,7.3))
    maximum = max(10,np.ceil(grid.max().max()/10)*10)
    im = ax.imshow(grid,cmap='Blues',vmin=0,vmax=maximum,aspect='auto')
    ax.grid(False)
    wrapped_roles = ['AI product\nmanager','AI research\nscientist','Data / BI\nanalyst',
                     'Data\nengineer','Data\nscientist','ML / AI\nengineer']
    ax.set_xticks(range(len(roles)),[label+f'\n(n={denominators[r]})' for label,r in zip(wrapped_roles,roles)],fontsize=9)
    ax.set_yticks(range(len(core)),[SKILL_LABELS.get(s,s.title()) for s in core])
    for i in range(len(core)):
        for j in range(len(roles)):
            value = grid.iloc[i,j]
            marker = ' •' if alias.iloc[i,j] else ''
            ax.text(j,i,f'{value:.0f}%{marker}',ha='center',va='center',
                    color='white' if value/maximum>.62 else INK,fontsize=10)
    fig.colorbar(im,ax=ax,pad=.025,label='Ad groups mentioning skill (%)')
    return fig


def state_coverage(results):
    rows = results['q4_state_coverage'].iloc[::-1]
    fig, ax = frame('Observed salary evidence varies across sampled states',
                    'Ad–state links by evidence category, with crude and role-standardized rates compared separately',
                    'Standardization uses pooled role weights for roles with at least 10 links in every state. Both dots use that common role set.\n'
                    'Observed pay can include nonannual amounts. Unknown categories reflect missing location or usable pay evidence. Source: Headcount Labs.',
                    size=(13,7.5),left=.13,right=.58,bottom=.26)
    y = np.arange(len(rows))
    categories = [
        ('salary_observed','Salary observed',TEAL), ('source_omitted','Source omitted pay',ORANGE),
        ('unresolved_source_pay','Unresolved pay','#9db4c9'), ('no_local_listed_source','No local listed source','#dce4eb'),
    ]
    left = np.zeros(len(rows))
    for name,label,color in categories:
        values = 100*rows[name].to_numpy()/rows.ad_state_links.to_numpy()
        ax.barh(y,values,left=left,height=.67,label=label,color=color)
        left += values
    ax.set_yticks(y,[f'{r.state_code}  (n={r.ad_state_links})' for r in rows.itertuples()])
    ax.xaxis.set_major_formatter(PercentFormatter(100))
    ax.set_xlim(0,100)
    ax.set_xlabel('Share of all ad–state links')
    ax.set_title('All six roles',loc='left',fontsize=11,color=INK,pad=8)
    ax.legend(loc='upper left',bbox_to_anchor=(-.02,-.16),ncol=2,frameon=False,fontsize=9)
    adj = fig.add_axes([.65,.26,.30,.54],sharey=ax)
    adj.spines[['top','left','right']].set_visible(False)
    adj.tick_params(axis='y',left=False,labelleft=False)
    adj.grid(axis='x',alpha=.18)
    for i,row in enumerate(rows.itertuples()):
        adj.plot([row.common_role_crude_pct,row.standardized_observed_pct],[i+.10,i-.10],color='#9bacba',lw=1.3)
    adj.scatter(rows.common_role_crude_pct,y+.10,s=34,facecolors='white',edgecolors=BLUE,label='Crude on common roles',zorder=3)
    adj.scatter(rows.standardized_observed_pct,y-.10,s=36,color=BLUE,marker='D',label='Role standardized',zorder=4)
    adj.set_xlim(0,100)
    adj.xaxis.set_major_formatter(PercentFormatter(100))
    adj.set_xlabel('Observed salary evidence')
    adj.set_title('Common-role comparison',loc='left',fontsize=11,color=INK,pad=8)
    adj.legend(loc='upper left',bbox_to_anchor=(-.02,-.16),frameon=False,fontsize=9)
    return fig


FIGURES = {
    '01_metro_volume':metro_volume, '02_metro_employment_context':metro_intensity,
    '03_pay_benchmarks':pay_by_role, '04_pay_sensitivity':pay_sensitivity,
    '05_skill_mentions':skill_heatmap, '06_state_salary_evidence':state_coverage,
}


def save_figures(results, folder):
    folder.mkdir(parents=True, exist_ok=True)
    for name, plot in FIGURES.items():
        figure = plot(results)
        for extension in ('png','svg'):
            figure.savefig(folder/(name+'.'+extension),dpi=180,facecolor='white')
        plt.close(figure)
