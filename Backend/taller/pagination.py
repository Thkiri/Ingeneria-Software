from rest_framework.pagination import PageNumberPagination


class TallerPageNumberPagination(PageNumberPagination):
    """
    Paginación estándar del taller.
    Mantiene 50 registros por defecto para vistas existentes y permite solicitar
    páginas más pequeñas (ej. ?page=1&page_size=6) en buscadores incrementales.
    """
    page_size = 50
    page_size_query_param = 'page_size'
    max_page_size = 50
