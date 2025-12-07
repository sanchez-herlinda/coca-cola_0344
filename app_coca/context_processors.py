from .models import Subtipo, Marca


def datos_menu(request):
    subtipos = Subtipo.objects.select_related('tipo').order_by('tipo__nombre', 'nombre')
    marcas = Marca.objects.order_by('nombre')
    carrito = request.session.get('carrito', {})
    conteo = sum(carrito.values())
    return {
        'menu_subtipos': subtipos,
        'menu_marcas': marcas,
        'carrito_conteo': conteo,
    }