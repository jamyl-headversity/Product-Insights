import os
import pandas as pd

# Viz stuff
import plotly.express as px
import plotly.io as pio
import plotly.graph_objects as go
import plotly.figure_factory as ff
from plotly.subplots import make_subplots

# Dashboard
import streamlit as st

# Show all columns
pd.set_option('display.max_columns', 100)
pd.set_option('display.max_rows', 50)

# Universal
QUERY_DATA_DIRECTORY = '../data/queried_data'

client_maturity = pd.read_csv(os.path.join(QUERY_DATA_DIRECTORY, 'Client Maturity.csv'))
client_status = pd.read_csv(os.path.join(QUERY_DATA_DIRECTORY, 'Client Status.csv'))    
client_data = pd.read_csv(os.path.join(QUERY_DATA_DIRECTORY, 'Client Data.csv'))
client_tiers = pd.read_csv(os.path.join(QUERY_DATA_DIRECTORY, 'Client Tiers.csv'))
user_data = pd.read_csv(os.path.join(QUERY_DATA_DIRECTORY, 'User Data.csv'))

# Merge Data
client_master_df = client_data.merge(client_status, on=['company_id','company'], how='inner')
client_master_df = client_master_df.merge(client_tiers, on=['company_id','company','company_status'], how='inner')
client_master_df = client_master_df.merge(client_maturity, on=['company_id'], how='left')

# Adjust columns

# Modify client status to binary options
client_master_df['client_status'] = client_master_df['company_status'].map({'Active':'Active','Expired':'Churned','Inactive':'Churned'})

# Create user running sums
client_master_df['active_user_running_sum'] = client_master_df['headversity_learner_running_sum'] + client_master_df['headversity_admin_running_sum']

# Create alternative adoption rate with a consistent eligible user denominator
client_master_df['max_eligible_users'] = client_master_df.groupby(['company_id'])['eligibility_running_sum'].transform('max')
client_master_df['running_adoption_rate'] = client_master_df['adoption_running_sum'] / client_master_df['max_eligible_users']

# Define column for companies with admins
admin_companies = user_data[user_data['role'].isin(['Admin','AdminLite'])].company_id.unique()
client_master_df['admin_status'] = client_master_df['company_id'].isin(admin_companies)
client_master_df['admin_status'] = client_master_df['admin_status'].map({
    True: 'Has Admin',
    False: 'No Admin'
})

# Overwrite utiliaztion rate to use consistent eligible user enominator
client_master_df['utilization_rate_licenses'] = client_master_df['headversity_user_sum'] / client_master_df['max_eligible_users']

# Define column for companies with cert
client_master_df['cert_status'] = client_master_df['company_enable_cert'].map({
    1: 'Has Cert',
    0: 'No Cert'
})

# CReate health scores
# Extract target metrics from 
metric_labels = ['company_id',
                 'month',
                 'running_account_age',
                 'running_adoption_rate',
                 'running_uptake_rate',
                 'running_learner_consistency',
                 'running_admin_consistency',
                 'utilization_rate_licenses',
                 'utilization_rate_adoption']

# Get and sort values from series
lcs = client_master_df['running_learner_consistency'].sort_values(ascending=True)
acs = client_master_df['running_admin_consistency'].sort_values(ascending=True)
urls = client_master_df['utilization_rate_licenses'].sort_values(ascending=True)
uras = client_master_df['utilization_rate_adoption'].sort_values(ascending=True)

# Get quartiles
lc_Q1 = lcs.quantile(0.25)
lc_Q3 = lcs.quantile(0.75)

ac_Q1 = acs.quantile(0.25)
ac_Q3 = acs.quantile(0.75)

url_Q1 = urls.quantile(0.25)
url_Q3 = urls.quantile(0.75)

ura_Q1 = uras.quantile(0.25)
ura_Q3 = uras.quantile(0.75)

# Get IQRs
lc_IQR = lc_Q3 - lc_Q1
ac_IQR = ac_Q3 - ac_Q1
url_IQR = url_Q3 - url_Q1
ura_IQR = ura_Q3 - ura_Q1

# Get upper bounds
lc_UB = lc_Q3 + lc_IQR * 1.5
ac_UB = ac_Q3 + ac_IQR * 1.5
url_UB = url_Q3 + url_IQR * 1.5
ura_UB = ura_Q3 + ura_IQR * 1.5

# Normalize consistency rates (just by max for now)
client_master_df['learner_consistency_n'] = client_master_df['running_learner_consistency'] / lc_UB
client_master_df['admin_consistency_n'] = client_master_df['running_admin_consistency'] / ac_UB
client_master_df['license_utilization_n'] = client_master_df['utilization_rate_licenses'] / url_UB
client_master_df['adoption_utilization_n'] = client_master_df['utilization_rate_adoption'] / ura_UB

# Roof normalized consistency rates to 1
client_master_df['learner_consistency_n'] = client_master_df['learner_consistency_n'].apply(lambda x : 1 if x > 1 else x)
client_master_df['admin_consistency_n'] = client_master_df['admin_consistency_n'].apply(lambda x : 1 if x > 1 else x)
client_master_df['license_utilization_n'] = client_master_df['license_utilization_n'].apply(lambda x : 1 if x > 1 else x)
client_master_df['adoption_utilization_n'] = client_master_df['adoption_utilization_n'].apply(lambda x : 1 if x > 1 else x)

# Create health score
weight = 1/6
client_master_df['engagement_score'] = (
    client_master_df['running_adoption_rate'] * weight +
    client_master_df['running_uptake_rate'] * weight +
    client_master_df['learner_consistency_n'] * weight +
    client_master_df['admin_consistency_n'] * weight +
    client_master_df['license_utilization_n'] * weight +
    client_master_df['adoption_utilization_n'] * weight
)

# Engagement labels
bins = [0, 0.2, 0.4, 0.6, 0.8, 1.1]
labels = [
    "Disengaged",
    "Minimally Engaged",
    "Moderately Engaged",
    "Strongly Engaged",
    "Fully Engaged"
]

client_master_df["engagement_label"] = pd.cut(
    client_master_df["engagement_score"],
    bins=bins,
    labels=labels,
    include_lowest=True,
    right=False  # interval includes the left edge, excludes right
)

# Rename Utilization rates for clarity
client_master_df = client_master_df.rename(columns={
    'utilization_rate_licenses': 'license_utilization_rate',
    'utilization_rate_adoption': 'adoption_utilization_rate'
})

#############################################################################################################################################################################################

# Get parameter lists
industries = client_master_df['industry'].unique().tolist()
tiers = client_master_df['employee_tier'].unique().tolist()
statuses = client_master_df['client_status'].unique().tolist()
target_metrics = ['running_adoption_rate','running_uptake_rate','running_learner_consistency','running_admin_consistency','license_utilization_rate','adoption_utilization_rate', 'engagement_score']
breakdowns = ['industry','employee_tier','client_status','admin_status', 'cert_status']
targets = {'running_adoption_rate': 0.25, 'running_uptake_rate': 0.5, 'running_learner_consistency': 5, 'running_admin_consistency': 10, 'license_utilization_rate': 0.01, 'adoption_utilization_rate': 0.05, 'engagement_score': 0.75}

#############################################################################################################################################################################################


st.title("Client Metrics Dashboard")

# Sidebar for all controls
st.sidebar.header("Filters & Settings")

# Main parameters
breakdown = st.sidebar.selectbox("Breakdown By", breakdowns, key="breakdown")
metric = st.sidebar.selectbox("Target Metric", target_metrics, key="metric")
agg = st.sidebar.selectbox("Aggregation", ['median', 'mean'], key="agg")

# Dynamic target line based on selected metric
default_target = targets.get(metric, 0.25)
target_line = st.sidebar.number_input(
    "Target Line", 
    value=default_target, 
    step=0.05,
    key="target_line",
    help=f"Default target for {metric}: {default_target}"
)

# Advanced settings in expander
with st.sidebar.expander("Advanced Settings"):
    MIN_TENURE = st.number_input("Min Tenure (months)", value=16, min_value=0, key="min_tenure")
    MAX_MONTHS = st.number_input("Max Months", value=12, min_value=1, key="max_months")
    MIN_CLIENTS = st.number_input("Min Clients", value=6, min_value=1, key="min_clients")
    table_month = st.number_input("Table Month", value=12, min_value=1, key="table_month")
    admin_check = st.checkbox("Has Admin Only", value=False, key="admin_check")

# Breakdown filter (dynamic based on breakdown selection)
if breakdown == 'industry':
    filter_options = industries
elif breakdown == 'employee_tier':
    filter_options = tiers
elif breakdown == 'client_status':
    filter_options = statuses
else:
    filter_options = client_master_df[breakdown].unique().tolist()

breakdown_filter = st.sidebar.multiselect(
    f"Filter {breakdown.replace('_', ' ').title()}", 
    filter_options,
    default=[]
)

# Generate button
if st.sidebar.button("Generate Chart", type="primary"):
    with st.spinner("Generating visualization..."):
        # Your existing function logic here
        viz_df = client_master_df.copy()
        
        if admin_check:
            viz_df = viz_df[viz_df['admin_status']=='Has Admin']
        
        if len(breakdown_filter) > 0:
            viz_df = viz_df[viz_df[breakdown].isin(breakdown_filter)]
        
        viz_df = viz_df[(viz_df['headversity_tenure_months'] >= MIN_TENURE) & 
                        (viz_df[breakdown] != 'Unspecified')].groupby(['month_number',breakdown]).agg({
                            metric:['mean','median','std','count'], 
                            'max_eligible_users':'sum',
                            'adoption_running_sum':'sum',
                            'active_user_running_sum':'sum'
                        }).reset_index()
        
        viz_df.columns = ['month_number', breakdown, f'{metric}_mean', f'{metric}_median', 
                         f'{metric}_std','company_count','license_sum','adopted_user_sum','active_user_sum']
        viz_df = viz_df[(viz_df['company_count'] >= MIN_CLIENTS) & (viz_df['month_number'] <= MAX_MONTHS)]
        
        # Legend ordering logic
        if breakdown == 'employee_tier':
            legend_order = ['1. Small Business','2. Mid-Market','3. Enterprise']
        elif breakdown == 'client_status':
            legend_order = ['Active','Churned']
        elif breakdown == 'admin_status':
            legend_order = ['Has Admin','No Admin']
        elif breakdown == 'cert_status':
            legend_order = ['Has Cert','No Cert']
        elif len(breakdown_filter) > 0:
            legend_order = breakdown_filter
        else:
            legend_order = viz_df[viz_df['month_number']==12].sort_values(
                by=f'{metric}_{agg}', ascending=False)[breakdown].unique()
        
        # Create chart
        fig = px.line(
            viz_df,
            x='month_number',
            y=f'{metric}_{agg}',
            color=breakdown,
            markers=True,
            title=f"{agg.title()} {metric.replace('_', ' ').title()} Over Time by {breakdown.replace('_', ' ').title()}",
            category_orders={breakdown: legend_order},
            labels={breakdown: breakdown.replace('_', ' ').title()},
            height=500
        )
        
        # Y-axis range
        if metric == 'engagement_score':
            r2 = 1
        elif viz_df[f'{metric}_{agg}'].max() >= 1:
            r2 = viz_df[f'{metric}_{agg}'].max() * 1.1
        elif viz_df[f'{metric}_{agg}'].max() < 0.3:
            r2 = 0.3
        else:
            r2 = 1
        
        fig.add_hline(
            y=target_line, 
            line_dash="dash", 
            line_color="red",
            annotation_text="Maturity Target",
            annotation_position="bottom right"
        )
        
        fig.update_xaxes(title_text="Month Number")
        fig.update_yaxes(title_text=f"{metric.replace('_', ' ').title()}", range=[0, r2])
        
        # Display chart
        st.plotly_chart(fig, use_container_width=True)
        
        # Display tables
        st.subheader("Month 12 Breakdown")
        st.dataframe(viz_df[viz_df['month_number']==12].sort_values(
            by=f'{metric}_{agg}', ascending=False))
        
        # Aggregate table
        if len(breakdown_filter) > 0:
            agg_table = client_master_df[client_master_df[breakdown].isin(breakdown_filter)]
        else:
            agg_table = client_master_df.copy()
        
        agg_table = agg_table[(agg_table['month_number']==table_month) & 
                             (agg_table['headversity_tenure_months'] >= MIN_TENURE) & 
                             (agg_table[breakdown] != 'Unspecified')].groupby('month_number').agg({
                                 metric:['mean','median','std','count'], 
                                 'max_eligible_users':'sum',
                                 'adoption_running_sum':'sum',
                                 'active_user_running_sum':'sum'
                             }).reset_index()
        
        agg_table.columns = ['month_number', f'{metric}_mean', f'{metric}_median', 
                            f'{metric}_std','company_count','license_sum','adopted_user_sum','active_user_sum']
        
        st.subheader("Aggregate Summary")
        st.dataframe(agg_table)