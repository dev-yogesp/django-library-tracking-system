from datetime import datetime

from celery import shared_task
from .models import Loan
from django.core.mail import send_mail
from django.conf import settings

@shared_task
def send_loan_notification(loan_id):
    try:
        loan = Loan.objects.get(id=loan_id)
        member_email = loan.member.user.email
        book_title = loan.book.title
        send_mail(
            subject='Book Loaned Successfully',
            message=f'Hello {loan.member.user.username},\n\nYou have successfully loaned "{book_title}".\nPlease return it by the due date.',
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[member_email],
            fail_silently=False,
        )
    except Loan.DoesNotExist:
        pass

@shared_task
def check_overdue_loans():
    """
    Check if loans are overdue daily
    """
    overdue_loans = Loan.objects.filter(is_returned=False, due_date__lt=datetime.today())
    print(f"There are {overdue_loans.count()} overdue loans!")
    for loan in overdue_loans:
        send_overdue_notification.delay(loan.id)

@shared_task
def send_overdue_notification(loan_id):
    try:
        loan = Loan.objects.get(id=loan_id)
        member_email = loan.member.user.email
        book_title = loan.book.title
        send_mail(
            subject='Book Loan Overdue',
            message=f'Hello {loan.member.user.username},\n\nYour book loan is overdue for the book "{book_title}".\nPlease return it immediately.',
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[member_email],
            fail_silently=False,
        )
    except Loan.DoesNotExist:
        pass