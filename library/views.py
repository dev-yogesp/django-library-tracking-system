from datetime import timedelta, datetime

from django.db.models import Q
from django.db.models.aggregates import Count
from django.utils import timezone
from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.pagination import LimitOffsetPagination
from rest_framework.response import Response

from .models import Author, Book, Member, Loan
from .pagination import DynamicPageSizePagination
from .serializers import AuthorSerializer, BookSerializer, MemberSerializer, LoanSerializer
from .tasks import send_loan_notification


class AuthorViewSet(viewsets.ModelViewSet):
    queryset = Author.objects.all()
    serializer_class = AuthorSerializer


class BookViewSet(viewsets.ModelViewSet):
    queryset = Book.objects.select_related("author").all()
    serializer_class = BookSerializer
    pagination_class = DynamicPageSizePagination

    @action(detail=True, methods=['post'])
    def loan(self, request, pk=None):
        book = self.get_object()
        if book.available_copies < 1:
            return Response({'error': 'No available copies.'}, status=status.HTTP_400_BAD_REQUEST)
        member_id = request.data.get('member_id')
        try:
            member = Member.objects.get(id=member_id)
        except Member.DoesNotExist:
            return Response({'error': 'Member does not exist.'}, status=status.HTTP_400_BAD_REQUEST)
        loan = Loan.objects.create(book=book, member=member)
        book.available_copies -= 1
        book.save()
        send_loan_notification.delay(loan.id)
        return Response({'status': 'Book loaned successfully.'}, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=['post'])
    def return_book(self, request, pk=None):
        book = self.get_object()
        member_id = request.data.get('member_id')
        try:
            loan = Loan.objects.get(book=book, member__id=member_id, is_returned=False)
        except Loan.DoesNotExist:
            return Response({'error': 'Active loan does not exist.'}, status=status.HTTP_400_BAD_REQUEST)
        loan.is_returned = True
        loan.return_date = timezone.now().date()
        loan.save()
        book.available_copies += 1
        book.save()
        return Response({'status': 'Book returned successfully.'}, status=status.HTTP_200_OK)


class MemberViewSet(viewsets.ModelViewSet):
    queryset = Member.objects.all()
    serializer_class = MemberSerializer

    @action(detail=False, methods=['get'], url_path='top-active')
    def top_active(self, request):
        result = []
        top_members = Member.objects.annotate(active_loans=Count('loans'), filter=Q(loans__is_returned=False)).order_by(
            '-active_loans')[:5]
        for member in top_members:
            result.append({"id": member.id, "username": member.user.username, "active_loans": member.active_loans})
        return Response(result, status=status.HTTP_200_OK)


class LoanViewSet(viewsets.ModelViewSet):
    queryset = Loan.objects.all()
    serializer_class = LoanSerializer

    @action(detail=True, methods=['post'])
    def extend_due_date(self, request, pk=None):
        additional_days = request.data.get('additional_days')
        try:
            additional_days = int(additional_days)
        except ValueError:
            return Response({'error': 'Additional days must be a number.'}, status=status.HTTP_400_BAD_REQUEST)
        loan = self.get_object()
        # loan is not overdue
        if loan.due_date < datetime.today().date():
            return Response({'error': 'Due date already passed'}, status=status.HTTP_400_BAD_REQUEST)
        # Extend the due date
        loan.due_date += timedelta(days=additional_days)
        loan.save()
        loan.refresh_from_db()
        return Response(LoanSerializer(loan).data, status=status.HTTP_202_ACCEPTED)
