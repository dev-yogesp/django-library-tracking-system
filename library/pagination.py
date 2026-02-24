from rest_framework.pagination import PageNumberPagination

class DynamicPageSizePagination(PageNumberPagination):
    page_size = 10  # Default page size
    page_size_query_param = 'page_size'  # Query parameter for client-defined size
    max_page_size = 100  # Optional: limit max page size to prevent abuse
