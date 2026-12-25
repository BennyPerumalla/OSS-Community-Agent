import json
from datetime import datetime, timedelta

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from oss_community_agent.ui.components import page_header
from oss_community_agent.ui.utils.approval_workflow import approval_workflow
from oss_community_agent.ui.utils.helpers import (
    create_status_badge,
    format_confidence_score,
    format_timestamp,
    get_chart_colors,
    truncate_text,
)

ACTION_LABELS = {
    "draft_generated": "Drafted a reply",
    "request_approved": "Approved",
    "approve": "Approved",
    "request_rejected": "Rejected",
    "reject": "Rejected",
    "post_failed": "Posting failed",
}


def render_logs_page():
    """Render the audit trail and the searchable request history"""
    db = approval_workflow.db
    page_header("Logs & Analytics", "Every question, draft and decision")

    audit_tab, requests_tab = st.tabs(["Audit log", "Requests & analytics"])
    with audit_tab:
        render_audit_trail(db, limit=200)
    with requests_tab:
        render_filters_section(db)
        filtered_data = get_filtered_data(db)
        render_summary_stats(filtered_data)
        render_analytics_charts(filtered_data)
        render_data_table(filtered_data)


def _describe_action(action):
    """Summarise the recorded details of one audit entry"""
    data = json.loads(action["action_data"] or "{}")
    kind = action["action_type"]
    if kind == "draft_generated":
        parts = [f"{(data.get('confidence') or 0) * 100:.0f}% confidence"]
        if data.get("sources"):
            parts.append(f"from {data['sources'][0]}")
        if data.get("flags"):
            parts.append(f"{len(data['flags'])} moderation flag(s)")
        return ", ".join(parts)
    if kind in ("request_approved", "approve"):
        posted = "posted to Reddit" if data.get("posted") else "simulated, not posted"
        return ("edited first, " if data.get("edited") else "") + posted
    return data.get("feedback") or data.get("reason") or data.get("error") or ""


def render_audit_trail(db, limit=50):
    """Render recorded actions, newest first"""
    actions = db.get_user_actions(limit=limit)
    if not actions:
        st.info("No activity yet. Run a sample question from the Dashboard.")
        return
    st.dataframe(
        pd.DataFrame(
            {
                "When (UTC)": [a["timestamp"] for a in actions],
                "Action": [ACTION_LABELS.get(a["action_type"], a["action_type"]) for a in actions],
                "By": [a["user_id"] for a in actions],
                "Question": [a["post_title"] or "" for a in actions],
                "Details": [_describe_action(a) for a in actions],
            }
        ),
        hide_index=True,
        width="stretch",
    )


def render_filters_section(db):
    """Render the advanced filters section"""
    
    st.markdown("<h3>🔍 Advanced Filters</h3>", unsafe_allow_html=True)
    
    with st.expander("🎛️ Filter Options", expanded=True):
        col1, col2, col3, col4 = st.columns(4)
        
        with col1:
            # Date range filter
            st.markdown("**📅 Date Range**")
            st.date_input(
                "Select date range:",
                value=(datetime.now().date() - timedelta(days=30), datetime.now().date()),
                key="date_range"
            )
        
        with col2:
            # Status filter
            st.markdown("**📋 Status**")
            status_options = ['All', 'pending', 'approved', 'rejected', 'processing']
            selected_status = st.multiselect(
                "Filter by status:",
                options=status_options[1:],  # Exclude 'All' from options
                default=[],
                key="status_filter"
            )
            if not selected_status:
                selected_status = status_options[1:]  # Default to all if none selected
        
        with col3:
            # Subreddit filter
            st.markdown("**🏷️ Subreddit**")
            all_requests = db.get_requests_by_filter({'limit': 1000})
            unique_subreddits = list(set(r['subreddit'] for r in all_requests if r['subreddit']))
            
            st.multiselect(
                "Filter by subreddit:",
                options=unique_subreddits,
                default=[],
                key="subreddit_filter"
            )
        
        with col4:
            # Confidence range filter
            st.markdown("**🎯 Confidence Range**")
            st.slider(
                "Confidence level:",
                min_value=0.0,
                max_value=1.0,
                value=(0.0, 1.0),
                step=0.1,
                key="confidence_range"
            )
        
        col1, col2, col3 = st.columns(3)
        
        with col1:
            # Search text filter
            st.text_input(
                "🔍 Search in titles and content:",
                placeholder="Enter keywords...",
                key="search_term"
            )
        
        with col2:
            # Author filter
            authors = list(set(r.get('post_author', '') for r in all_requests if r.get('post_author')))
            st.multiselect(
                "👤 Filter by author:",
                options=authors,
                default=[],
                key="author_filter"
            )
        
        with col3:
            # Moderation score filter
            st.slider(
                "🛡️ Max risk score:",
                min_value=0.0,
                max_value=1.0,
                value=1.0,
                step=0.1,
                key="moderation_threshold"
            )

def get_filtered_data(db):
    """Apply all filters and return filtered data"""
    
    # Build filter dictionary
    filters = {}
    
    # Date range
    if len(st.session_state.get('date_range', [])) == 2:
        date_from, date_to = st.session_state.date_range
        filters['date_from'] = date_from.strftime('%Y-%m-%d')
        filters['date_to'] = (date_to + timedelta(days=1)).strftime('%Y-%m-%d')  # Include full day
    
    # Get all requests with date filter
    filters['limit'] = 5000  # Large limit for comprehensive analysis
    all_requests = db.get_requests_by_filter(filters)
    
    # Apply additional filters
    filtered_requests = []
    
    for request in all_requests:
        # Status filter
        if st.session_state.get('status_filter') and request['status'] not in st.session_state.status_filter:
            continue
        
        # Subreddit filter
        if st.session_state.get('subreddit_filter') and request['subreddit'] not in st.session_state.subreddit_filter:
            continue
        
        # Confidence filter
        confidence = (request.get('agent_confidence') or 0)
        conf_min, conf_max = st.session_state.get('confidence_range', (0.0, 1.0))
        if not (conf_min <= confidence <= conf_max):
            continue
        
        # Search term filter
        search_term = st.session_state.get('search_term', '').lower()
        if search_term:
            searchable_text = f"{request.get('post_title', '')} {request.get('post_content', '')}".lower()
            if search_term not in searchable_text:
                continue
        
        # Author filter
        if st.session_state.get('author_filter') and request.get('post_author') not in st.session_state.author_filter:
            continue
        
        # Moderation score filter
        moderation_score = (request.get('moderation_score') or 0)
        if moderation_score is not None and moderation_score > st.session_state.get('moderation_threshold', 1.0):
            continue
        
        filtered_requests.append(request)
    
    return filtered_requests

def render_summary_stats(filtered_data):
    """Render summary statistics for filtered data"""
    
    if not filtered_data:
        st.warning("No data matches your current filters.")
        return
    
    st.markdown("<h3>📈 Filtered Results Summary</h3>", unsafe_allow_html=True)
    
    col1, col2, col3, col4, col5 = st.columns(5)
    
    with col1:
        st.metric("Total Requests", len(filtered_data))
    
    with col2:
        approved = sum(1 for r in filtered_data if r['status'] == 'approved')
        st.metric("Approved", approved)
    
    with col3:
        rejected = sum(1 for r in filtered_data if r['status'] == 'rejected')
        st.metric("Rejected", rejected)
    
    with col4:
        pending = sum(1 for r in filtered_data if r['status'] == 'pending')
        st.metric("Pending", pending)
    
    with col5:
        if filtered_data:
            avg_confidence = sum((r.get('agent_confidence') or 0) for r in filtered_data) / len(filtered_data)
            st.metric("Avg Confidence", f"{avg_confidence*100:.1f}%")
        else:
            st.metric("Avg Confidence", "N/A")

def render_analytics_charts(filtered_data):
    """Render analytics charts for filtered data"""
    
    if not filtered_data:
        return
    
    st.markdown("<h3>📊 Visual Analytics</h3>", unsafe_allow_html=True)
    
    # Convert to DataFrame for easier plotting
    df = pd.DataFrame(filtered_data)
    df['created_at'] = pd.to_datetime(df['created_at'])
    df['date'] = df['created_at'].dt.date
    
    col1, col2 = st.columns(2)
    
    with col1:
        # Status distribution pie chart
        status_counts = df['status'].value_counts()
        
        fig_pie = go.Figure(data=[go.Pie(
            labels=status_counts.index,
            values=status_counts.values,
            hole=0.4,
            textfont_size=12,
            marker=dict(colors=[
                get_chart_colors()['success'] if status == 'approved' 
                else get_chart_colors()['error'] if status == 'rejected'
                else get_chart_colors()['warning'] if status == 'pending'
                else get_chart_colors()['info']
                for status in status_counts.index
            ])
        )])
        
        fig_pie.update_layout(
            title="Status Distribution",
            title_font=dict(size=16, color='#1e293b'),
            height=350,
            margin=dict(l=0, r=0, t=40, b=0)
        )
        
        st.plotly_chart(fig_pie, width="stretch")
    
    with col2:
        # Confidence score histogram
        confidence_scores = [(r.get('agent_confidence') or 0) * 100 for r in filtered_data]
        
        fig_hist = go.Figure(data=[go.Histogram(
            x=confidence_scores,
            nbinsx=20,
            marker_color=get_chart_colors()['primary'],
            opacity=0.7
        )])
        
        fig_hist.update_layout(
            title="Confidence Score Distribution",
            title_font=dict(size=16, color='#1e293b'),
            xaxis_title="Confidence Score (%)",
            yaxis_title="Count",
            height=350,
            margin=dict(l=0, r=0, t=40, b=0)
        )
        
        st.plotly_chart(fig_hist, width="stretch")
    
    # Timeline chart
    if len(df) > 1:
        daily_counts = df.groupby('date').agg({
            'id': 'count',
            'status': lambda x: (x == 'approved').sum()
        }).rename(columns={'id': 'total_requests', 'status': 'approved_requests'})
        daily_counts['approval_rate'] = (daily_counts['approved_requests'] / daily_counts['total_requests'] * 100).fillna(0)
        
        fig_timeline = go.Figure()
        
        # Add total requests
        fig_timeline.add_trace(go.Scatter(
            x=daily_counts.index,
            y=daily_counts['total_requests'],
            mode='lines+markers',
            name='Total Requests',
            line=dict(color=get_chart_colors()['primary'], width=3),
            yaxis='y'
        ))
        
        # Add approval rate on secondary y-axis
        fig_timeline.add_trace(go.Scatter(
            x=daily_counts.index,
            y=daily_counts['approval_rate'],
            mode='lines+markers',
            name='Approval Rate (%)',
            line=dict(color=get_chart_colors()['success'], width=3),
            yaxis='y2'
        ))
        
        fig_timeline.update_layout(
            title="Request Volume and Approval Rate Over Time",
            title_font=dict(size=16, color='#1e293b'),
            xaxis_title="Date",
            yaxis=dict(title="Total Requests", side='left'),
            yaxis2=dict(title="Approval Rate (%)", side='right', overlaying='y'),
            height=400,
            margin=dict(l=0, r=0, t=40, b=0)
        )
        
        st.plotly_chart(fig_timeline, width="stretch")
    
    # Subreddit activity
    if 'subreddit' in df.columns:
        subreddit_counts = df['subreddit'].value_counts().head(10)
        
        fig_bar = go.Figure(data=[go.Bar(
            x=subreddit_counts.values,
            y=[f"r/{sub}" for sub in subreddit_counts.index],
            orientation='h',
            marker_color=get_chart_colors()['secondary']
        )])
        
        fig_bar.update_layout(
            title="Top 10 Most Active Subreddits",
            title_font=dict(size=16, color='#1e293b'),
            xaxis_title="Number of Requests",
            height=400,
            margin=dict(l=0, r=0, t=40, b=0)
        )
        
        st.plotly_chart(fig_bar, width="stretch")

def render_data_table(filtered_data):
    """Render detailed data table with export functionality"""
    
    if not filtered_data:
        return
    
    st.markdown("<h3>📋 Detailed Request Log</h3>", unsafe_allow_html=True)
    
    # Export functionality
    col1, col2, col3 = st.columns([1, 1, 2])
    
    stamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    with col1:
        st.download_button(
            "Download CSV", pd.DataFrame(filtered_data).to_csv(index=False), f"agent_requests_{stamp}.csv", "text/csv",
            width="stretch",
        )

    with col2:
        st.download_button(
            "Download JSON", json.dumps(filtered_data, indent=2, default=str), f"agent_requests_{stamp}.json",
            "application/json", width="stretch",
        )

    # Pagination
    items_per_page = 25
    total_items = len(filtered_data)
    total_pages = (total_items + items_per_page - 1) // items_per_page
    
    if total_pages > 1:
        page = st.selectbox(
            f"Page (showing {min(items_per_page, total_items)} of {total_items} items):",
            range(1, total_pages + 1)
        )
        start_idx = (page - 1) * items_per_page
        end_idx = min(start_idx + items_per_page, total_items)
        page_data = filtered_data[start_idx:end_idx]
    else:
        page_data = filtered_data[:items_per_page]
    
    # Sortable table
    sort_by = st.selectbox(
        "Sort by:",
        options=['created_at', 'status', 'subreddit', 'agent_confidence', 'moderation_score'],
        format_func=lambda x: {
            'created_at': 'Date Created',
            'status': 'Status',
            'subreddit': 'Subreddit',
            'agent_confidence': 'Confidence Score',
            'moderation_score': 'Moderation Score'
        }[x]
    )
    
    sort_desc = st.checkbox("Sort descending", value=True)
    
    # Sort the page data
    page_data = sorted(
        page_data,
        key=lambda x: (x.get(sort_by) is not None, x.get(sort_by) or 0),
        reverse=sort_desc
    )
    
    # Render table
    for request in page_data:
        with st.expander(
            f"📝 {truncate_text(request['post_title'], 80)} • r/{request['subreddit']} • {format_timestamp(request['created_at'])}",
            expanded=False
        ):
            col1, col2, col3 = st.columns(3)
            
            with col1:
                st.markdown(f"**ID:** `{request['id']}`")
                st.markdown(f"**Status:** {create_status_badge(request['status'])}", unsafe_allow_html=True)
                st.markdown(f"**Created:** {format_timestamp(request['created_at'])}")
                st.markdown(f"**Author:** u/{request.get('post_author', 'Unknown')}")
            
            with col2:
                st.markdown(f"**Subreddit:** r/{request['subreddit']}")
                st.markdown(f"**Confidence:** {format_confidence_score(request.get('agent_confidence'))}")
                
                moderation_score = (request.get('moderation_score') or 0)
                mod_color = "🟢" if moderation_score < 0.3 else "🟡" if moderation_score < 0.7 else "🔴"
                st.markdown(f"**Risk:** {mod_color} {moderation_score*100:.0f}%")
                
                if request.get('processing_time'):
                    st.markdown(f"**Processing:** {request['processing_time']:.2f}s")
            
            with col3:
                if request.get('post_url'):
                    st.markdown(f"[🔗 View on Reddit]({request['post_url']})")
                
                if request.get('human_feedback'):
                    st.markdown(f"**Feedback:** {truncate_text(request['human_feedback'], 50)}")
                
                if request['status'] == 'pending':
                    st.caption("Review this in the Approval Queue.")

            # Show content in expandable sections
            for label, field in (("Original question", "post_content"), ("Draft", "drafted_reply")):
                if request.get(field):
                    st.markdown(f"**{label}**")
                    st.text(request[field])
            if request.get('final_reply') and request['final_reply'] != request.get('drafted_reply'):
                st.markdown("**Approved text (edited)**")
                st.text(request['final_reply'])
