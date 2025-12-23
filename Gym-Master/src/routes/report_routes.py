from flask import render_template
from flask_login import login_required
from datetime import date, datetime, timedelta
from sqlalchemy import func
from dateutil.relativedelta import relativedelta
from . import reports
from src.models import db, Member, Plan, Transaction, Attendance

@reports.route('/')
@login_required
def analytics():
    today = date.today()
    month_start = today.replace(day=1)
    last_month_start = (month_start - timedelta(days=1)).replace(day=1)
    
    # 1. 6-MONTH TRENDS
    monthly_trends = []
    for i in range(5, -1, -1):
        target_month = today - relativedelta(months=i)
        start_date = target_month.replace(day=1)
        end_date = (start_date + relativedelta(months=1)) - timedelta(days=1)
        
        month_revenue = db.session.query(func.sum(Transaction.amount)).filter(
            Transaction.date >= start_date,
            Transaction.date <= end_date
        ).scalar() or 0
        
        new_joins = Member.query.filter(
            Member.join_date >= start_date,
            Member.join_date <= end_date
        ).count()
        
        monthly_trends.append({
            'month': start_date.strftime('%b'),
            'revenue': month_revenue,
            'joins': new_joins
        })

    # 2. CASH COLLECTION
    cash_this_month = monthly_trends[-1]['revenue']
    cash_last_month = db.session.query(func.sum(Transaction.amount)).filter(
        Transaction.date >= last_month_start,
        Transaction.date < month_start
    ).scalar() or 0
    
    growth = 0
    if cash_last_month > 0:
        growth = round(((cash_this_month - cash_last_month) / cash_last_month) * 100, 1)

    # 3. LTV
    total_revenue_all_time = db.session.query(func.sum(Transaction.amount)).scalar() or 0
    unique_paying_members = db.session.query(func.count(func.distinct(Transaction.member_id))).scalar() or 0
    avg_ltv = total_revenue_all_time / unique_paying_members if unique_paying_members > 0 else 0

    # 4. TOP MEMBERS
    top_ltv_members = db.session.query(
        Member.name, 
        func.sum(Transaction.amount).label('total_spent')
    ).join(Transaction, Member.id == Transaction.member_id)\
     .group_by(Member.id)\
     .order_by(func.sum(Transaction.amount).desc())\
     .limit(5).all()

    # 5. AT-RISK MEMBERS (FIXED QUERY)
    ten_days_ago = datetime.now() - timedelta(days=10)
    
    # Get IDs of anyone who HAS attended in the last 10 days
    active_ids = db.session.query(Attendance.member_id).filter(
        Attendance.timestamp >= ten_days_ago
    ).subquery()
    
    # Count members who are NOT in that list
    at_risk_count = db.session.query(Member).filter(
        Member.status == 'Active',
        ~Member.id.in_(active_ids)
    ).count()

    # 6. OVERDUE
    overdue_query = db.session.query(Member, Plan).join(Plan).filter(
        Member.status == 'Active',
        Member.expiry_date < today
    ).all()
    overdue_value = sum(p.price for m, p in overdue_query)
    overdue_count = len(overdue_query)

    # 7. PEAK HOURS (SQLite Safe)
    start_30_days = today - timedelta(days=30)
    recent_attendance = db.session.query(Attendance.timestamp).filter(
        Attendance.timestamp >= start_30_days
    ).all()
    
    peak_hours = {}
    for (ts,) in recent_attendance:
        if isinstance(ts, str):
            try: ts = datetime.strptime(ts, '%Y-%m-%d %H:%M:%S')
            except: continue
        if ts:
            h = ts.hour
            peak_hours[h] = peak_hours.get(h, 0) + 1

    # 8. PLAN DISTRIBUTION
    total_m = Member.query.count()
    plan_dist = db.session.query(Plan.name, func.count(Member.id)).join(Member).group_by(Plan.name).all()

    return render_template('reports.html',
        active_page='reports',
        cash_collection=cash_this_month,
        growth=growth,
        avg_ltv=avg_ltv,
        top_ltv_members=top_ltv_members,
        monthly_trends=monthly_trends,
        overdue_value=overdue_value,
        overdue_count=overdue_count,
        at_risk_count=at_risk_count,
        peak_hours=peak_hours,
        plan_distribution=plan_dist,
        total_members=total_m
    )