from flask import Blueprint, render_template, request, flash, redirect, url_for
from flask_login import login_required
from datetime import datetime, date
from sqlalchemy import func
from src.models import db, Expense, Transaction

finance_bp = Blueprint('finance', __name__)

@finance_bp.route('/')
@login_required
def finance_dashboard():
    # 1. FETCH DATA
    total_revenue = db.session.query(func.sum(Transaction.amount)).scalar() or 0
    total_expenses = db.session.query(func.sum(Expense.amount)).scalar() or 0
    
    recent_transactions = Transaction.query.order_by(Transaction.date.desc()).limit(10).all()
    expenses = Expense.query.order_by(Expense.date.desc()).all()

    return render_template(
        'finance.html',
        active_page='finance',
        total_revenue=total_revenue,
        total_expenses=total_expenses,
        profit=total_revenue - total_expenses,
        income=total_revenue, 
        expense=total_expenses, 
        expenses=expenses,
        transactions=recent_transactions,
        now=datetime.now()
    )

# --- THIS IS THE MISSING ROUTE CAUSING THE ERROR ---
@finance_bp.route('/add_expense', methods=['POST'])
@login_required
def add_expense():
    try:
        amount = float(request.form.get('amount', 0))
        description = request.form.get('description', '')
        category = request.form.get('category', 'Other')
        exp_date_str = request.form.get('date')
        
        # Handle date parsing safely
        if exp_date_str:
            exp_date = datetime.strptime(exp_date_str, '%Y-%m-%d').date()
        else:
            exp_date = date.today()

        new_expense = Expense(
            amount=amount,
            description=description,
            category=category,
            payment_method="Cash",
            date=exp_date
        )
        db.session.add(new_expense)
        db.session.commit()
        flash('Expense recorded successfully!', 'success')
        
    except Exception as e:
        db.session.rollback()
        flash(f'Error adding expense: {str(e)}', 'danger')
        
    return redirect(url_for('finance.finance_dashboard'))