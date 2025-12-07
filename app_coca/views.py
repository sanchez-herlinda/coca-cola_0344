from decimal import Decimal
from functools import wraps
from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.db import transaction

from .forms import (
    FormularioRegistro, FormularioLogin, FormularioCheckout, FormularioDireccion,
    FormularioTipo, FormularioSubtipo, FormularioMarca, FormularioProducto,
    FormularioPresentacion, FormularioDetalleProducto, FormularioPromocion,
    FormularioPromocionItem, FormularioServicio, FormularioDetalleServicio,
    FormularioUsuarioAdmin
)
from .models import (
    Usuario, Direccion, Tipo, Subtipo, Marca, Producto, Presentacion,
    DetalleProducto, Promocion, PromocionItem, Pedido, DetallePedido,
    ServicioSolicitado, DetalleServicio
)


def _es_admin(usuario):
    return usuario.is_authenticated and usuario.es_admin


def requiere_admin(vista):
    @wraps(vista)
    def wrapper(request, *args, **kwargs):
        if not _es_admin(request.user):
            messages.error(request, 'No tienes permiso para entrar aquí.')
            return redirect('inicio')
        return vista(request, *args, **kwargs)
    return wrapper


def _obtener_carrito(request):
    return request.session.get('carrito', {})


def _guardar_carrito(request, carrito):
    request.session['carrito'] = carrito
    request.session.modified = True


def inicio(request):
    hoy = timezone.localdate()
    promociones = Promocion.objects.filter(fecha_inicio__lte=hoy, fecha_fin__gte=hoy).order_by('fecha_fin')
    destacados = Presentacion.objects.select_related('producto', 'producto__marca').filter(stock__gt=0)[:8]
    return render(request, 'usuario/inicio.html', {
        'promociones': promociones,
        'destacados': destacados,
    })


def promociones(request):
    registros = Promocion.objects.order_by('-fecha_fin')
    return render(request, 'usuario/promociones.html', {'promociones': registros})


def productos(request):
    presentaciones = Presentacion.objects.select_related('producto', 'producto__marca', 'producto__subtipo').all()
    marca_id = request.GET.get('marca')
    retornable = request.GET.get('retornable')
    if marca_id:
        presentaciones = presentaciones.filter(producto__marca_id=marca_id)
    if retornable == '1':
        presentaciones = presentaciones.filter(producto__es_retornable=True)
    return render(request, 'usuario/productos.html', {
        'presentaciones': presentaciones,
        'titulo': 'Todos los productos',
    })


def productos_por_subtipo(request, subtipo_id):
    subtipo = get_object_or_404(Subtipo, id=subtipo_id)
    presentaciones = Presentacion.objects.select_related('producto', 'producto__marca', 'producto__subtipo').filter(producto__subtipo=subtipo)
    return render(request, 'usuario/productos.html', {
        'presentaciones': presentaciones,
        'subtipo_actual': subtipo,
        'titulo': f'Productos de {subtipo.nombre}',
    })


def productos_por_marca(request, marca_id):
    marca = get_object_or_404(Marca, id=marca_id)
    presentaciones = Presentacion.objects.select_related('producto', 'producto__marca', 'producto__subtipo').filter(producto__marca=marca)
    return render(request, 'usuario/productos.html', {
        'presentaciones': presentaciones,
        'marca_actual': marca,
        'titulo': f'Productos de {marca.nombre}',
    })


def detalle_producto(request, presentacion_id):
    presentacion = get_object_or_404(Presentacion.objects.select_related('producto', 'detalle_producto', 'producto__marca', 'producto__subtipo'), id=presentacion_id)
    promociones = presentacion.promociones.select_related('promocion').all()
    return render(request, 'usuario/detalle_producto.html', {
        'presentacion': presentacion,
        'promociones': promociones,
    })


def agregar_al_carrito(request, presentacion_id):
    presentacion = get_object_or_404(Presentacion, id=presentacion_id)
    carrito = _obtener_carrito(request)
    clave = str(presentacion.id)
    carrito[clave] = carrito.get(clave, 0) + 1
    _guardar_carrito(request, carrito)
    messages.success(request, f'{presentacion.producto.nombre} agregado al carrito.')
    return redirect('detalle_producto', presentacion_id=presentacion_id)


def ver_carrito(request):
    carrito = _obtener_carrito(request)
    ids = carrito.keys()
    presentaciones = Presentacion.objects.select_related('producto').filter(id__in=ids)
    items = []
    subtotal = Decimal('0.00')
    for presentacion in presentaciones:
        cantidad = carrito.get(str(presentacion.id), 0)
        parcial = presentacion.precio_base * cantidad
        subtotal += parcial
        items.append({
            'presentacion': presentacion,
            'cantidad': cantidad,
            'subtotal': parcial,
        })
    impuestos = subtotal * Decimal('0.16')
    total = subtotal + impuestos
    return render(request, 'usuario/carrito.html', {
        'items': items,
        'subtotal': subtotal,
        'impuestos': impuestos,
        'total': total,
    })


def actualizar_carrito(request, presentacion_id):
    if request.method == 'POST':
        cantidad = int(request.POST.get('cantidad', 1))
        carrito = _obtener_carrito(request)
        clave = str(presentacion_id)
        if cantidad > 0:
            carrito[clave] = cantidad
        else:
            carrito.pop(clave, None)
        _guardar_carrito(request, carrito)
        messages.info(request, 'Carrito actualizado.')
    return redirect('ver_carrito')


def eliminar_del_carrito(request, presentacion_id):
    carrito = _obtener_carrito(request)
    carrito.pop(str(presentacion_id), None)
    _guardar_carrito(request, carrito)
    messages.info(request, 'Producto eliminado del carrito.')
    return redirect('ver_carrito')


@login_required
def checkout(request):
    carrito = _obtener_carrito(request)
    if not carrito:
        messages.warning(request, 'Tu carrito está vacío.')
        return redirect('productos')

    presentaciones = Presentacion.objects.select_related('producto').filter(id__in=carrito.keys())
    items = []
    subtotal = Decimal('0.00')
    for presentacion in presentaciones:
        cantidad = carrito[str(presentacion.id)]
        parcial = presentacion.precio_base * cantidad
        subtotal += parcial
        items.append({
            'presentacion': presentacion,
            'cantidad': cantidad,
            'subtotal': parcial,
        })
    impuestos = subtotal * Decimal('0.16')
    total = subtotal + impuestos

    if request.method == 'POST':
        formulario = FormularioCheckout(request.POST, usuario=request.user)
        if formulario.is_valid():
            datos = formulario.cleaned_data
            try:
                with transaction.atomic():
                    if datos['usar_nueva']:
                        direccion = Direccion.objects.create(
                            usuario=request.user,
                            calle=datos['calle'],
                            colonia=datos['colonia'],
                            codigo_postal=datos['codigo_postal'],
                            ciudad=datos['ciudad'],
                            numero=datos['numero'],
                        )
                    else:
                        direccion = datos['direccion_existente']

                    pedido = Pedido.objects.create(
                        usuario=request.user,
                        direccion=direccion,
                        estado_pedido='pagado',
                        total=total,
                        metodo_pago=datos['metodo_pago'],
                    )

                    for item in items:
                        DetallePedido.objects.create(
                            pedido=pedido,
                            presentacion=item['presentacion'],
                            cantidad=item['cantidad'],
                            precio_unitario=item['presentacion'].precio_base,
                        )
                        item['presentacion'].stock = max(0, item['presentacion'].stock - item['cantidad'])
                        item['presentacion'].save()

                    request.session['carrito'] = {}
                    messages.success(request, f'Compra realizada. Pedido #{pedido.id}')
                    return redirect('detalle_pedido_usuario', pedido_id=pedido.id)
            except Exception as error:
                messages.error(request, f'Ocurrió un problema al guardar el pedido: {error}')
    else:
        formulario = FormularioCheckout(usuario=request.user)

    return render(request, 'usuario/checkout.html', {
        'formulario': formulario,
        'items': items,
        'subtotal': subtotal,
        'impuestos': impuestos,
        'total': total,
    })


def iniciar_sesion(request):
    if request.user.is_authenticated:
        return redirect('inicio')
    formulario = FormularioLogin(request.POST or None)
    if request.method == 'POST' and formulario.is_valid():
        email = formulario.cleaned_data['email']
        password = formulario.cleaned_data['password']
        usuario = authenticate(request, email=email, password=password)
        if usuario:
            login(request, usuario)
            messages.success(request, f'Bienvenido {usuario.get_short_name() or usuario.email}')
            return redirect(request.GET.get('next', 'inicio'))
        messages.error(request, 'Credenciales incorrectas.')
    return render(request, 'usuario/login.html', {'formulario': formulario})


@login_required
def cerrar_sesion(request):
    logout(request)
    messages.info(request, 'Sesión cerrada.')
    return redirect('inicio')


def registro(request):
    if request.user.is_authenticated:
        return redirect('inicio')
    formulario = FormularioRegistro(request.POST or None)
    if request.method == 'POST' and formulario.is_valid():
        formulario.save()
        messages.success(request, 'Cuenta creada. Ahora inicia sesión.')
        return redirect('iniciar_sesion')
    return render(request, 'usuario/registro.html', {'formulario': formulario})


@login_required
def perfil(request):
    direcciones = request.user.direcciones.all()
    pedidos = request.user.pedidos.select_related('direccion').order_by('-fecha_pedido')
    formulario_direccion = FormularioDireccion(request.POST or None)
    if request.method == 'POST' and formulario_direccion.is_valid():
        nueva = formulario_direccion.save(commit=False)
        nueva.usuario = request.user
        nueva.save()
        messages.success(request, 'Dirección guardada.')
        return redirect('perfil')
    return render(request, 'usuario/perfil.html', {
        'direcciones': direcciones,
        'pedidos': pedidos,
        'formulario_direccion': formulario_direccion,
    })


@login_required
def detalle_pedido_usuario(request, pedido_id):
    pedido = get_object_or_404(Pedido.objects.prefetch_related('detalles__presentacion__producto'), id=pedido_id, usuario=request.user)
    return render(request, 'usuario/detalle_producto.html', {
        'pedido_usuario': pedido,
    })


# -------------------------------------------------------
# Panel administrador (CRUD sencillos)
# -------------------------------------------------------

MODELOS_ADMIN = {
    'usuarios': {
        'titulo': 'Usuarios',
        'modelo': Usuario,
        'form': FormularioUsuarioAdmin,
        'campos_listado': ['email', 'nombre', 'apellido', 'es_admin', 'fecha_registro'],
        'orden': '-fecha_registro',
    },
    'tipos': {
        'titulo': 'Tipos',
        'modelo': Tipo,
        'form': FormularioTipo,
        'campos_listado': ['nombre'],
        'orden': 'nombre',
    },
    'subtipos': {
        'titulo': 'Subtipos',
        'modelo': Subtipo,
        'form': FormularioSubtipo,
        'campos_listado': ['tipo', 'nombre'],
        'orden': 'tipo__nombre',
    },
    'marcas': {
        'titulo': 'Marcas',
        'modelo': Marca,
        'form': FormularioMarca,
        'campos_listado': ['nombre'],
        'orden': 'nombre',
    },
    'productos': {
        'titulo': 'Productos',
        'modelo': Producto,
        'form': FormularioProducto,
        'campos_listado': ['nombre', 'marca', 'subtipo', 'es_retornable'],
        'orden': 'nombre',
    },
    'detalles-producto': {
        'titulo': 'Detalles de producto',
        'modelo': DetalleProducto,
        'form': FormularioDetalleProducto,
        'campos_listado': ['contenido_neto', 'sabor', 'material_envase'],
        'orden': 'contenido_neto',
    },
    'presentaciones': {
        'titulo': 'Presentaciones',
        'modelo': Presentacion,
        'form': FormularioPresentacion,
        'campos_listado': ['producto', 'nombre_presentacion', 'precio_base', 'stock'],
        'orden': 'producto__nombre',
    },
    'promociones': {
        'titulo': 'Promociones',
        'modelo': Promocion,
        'form': FormularioPromocion,
        'campos_listado': ['nombre', 'fecha_inicio', 'fecha_fin'],
        'orden': '-fecha_fin',
    },
    'promociones-items': {
        'titulo': 'Productos en promoción',
        'modelo': PromocionItem,
        'form': FormularioPromocionItem,
        'campos_listado': ['promocion', 'presentacion', 'cantidad_minima'],
        'orden': 'promocion__nombre',
    },
    'servicios': {
        'titulo': 'Servicios solicitados',
        'modelo': ServicioSolicitado,
        'form': FormularioServicio,
        'campos_listado': ['titulo', 'usuario', 'estado', 'fecha_registro'],
        'orden': '-fecha_registro',
    },
    'detalles-servicio': {
        'titulo': 'Detalles de servicio',
        'modelo': DetalleServicio,
        'form': FormularioDetalleServicio,
        'campos_listado': ['servicio', 'comentario', 'fecha'],
        'orden': '-fecha',
    },
}


@requiere_admin
def panel_admin(request):
    conteo = {clave: info['modelo'].objects.count() for clave, info in MODELOS_ADMIN.items()}
    pedidos_total = Pedido.objects.count()
    return render(request, 'admin/panel.html', {
        'conteos': conteo,
        'pedidos_total': pedidos_total,
    })


def _obtener_config_modelo(clave):
    if clave not in MODELOS_ADMIN:
        raise KeyError('Modelo no registrado')
    return MODELOS_ADMIN[clave]


@requiere_admin
def admin_listado_modelo(request, clave):
    config = _obtener_config_modelo(clave)
    objetos = config['modelo'].objects.order_by(config.get('orden', 'id'))
    return render(request, 'admin/listado_modelo.html', {
        'config': config,
        'objetos': objetos,
        'clave': clave,
    })


@requiere_admin
def admin_crear_modelo(request, clave):
    config = _obtener_config_modelo(clave)
    formulario = config['form'](request.POST or None)
    if request.method == 'POST' and formulario.is_valid():
        formulario.save()
        messages.success(request, 'Registro creado.')
        return redirect('admin_listado_modelo', clave=clave)
    return render(request, 'admin/formulario_modelo.html', {
        'config': config,
        'formulario': formulario,
        'accion': 'Crear',
        'clave': clave,
    })


@requiere_admin
def admin_editar_modelo(request, clave, obj_id):
    config = _obtener_config_modelo(clave)
    objeto = get_object_or_404(config['modelo'], id=obj_id)
    formulario = config['form'](request.POST or None, instance=objeto)
    if request.method == 'POST' and formulario.is_valid():
        formulario.save()
        messages.success(request, 'Registro actualizado.')
        return redirect('admin_listado_modelo', clave=clave)
    return render(request, 'admin/formulario_modelo.html', {
        'config': config,
        'formulario': formulario,
        'accion': 'Editar',
        'clave': clave,
    })


@requiere_admin
def admin_eliminar_modelo(request, clave, obj_id):
    config = _obtener_config_modelo(clave)
    objeto = get_object_or_404(config['modelo'], id=obj_id)
    if request.method == 'POST':
        objeto.delete()
        messages.info(request, 'Registro eliminado.')
        return redirect('admin_listado_modelo', clave=clave)
    return render(request, 'admin/formulario_modelo.html', {
        'config': config,
        'formulario': None,
        'accion': 'Eliminar',
        'objeto': objeto,
        'clave': clave,
    })


@requiere_admin
def admin_pedidos(request):
    pedidos = Pedido.objects.select_related('usuario', 'direccion').order_by('-fecha_pedido')
    return render(request, 'admin/listado_modelo.html', {
        'config': {
            'titulo': 'Pedidos',
            'campos_listado': ['id', 'usuario', 'estado_pedido', 'total', 'fecha_pedido'],
        },
        'objetos': pedidos,
        'clave': 'pedidos',
        'es_pedidos': True,
    })


@requiere_admin
def admin_detalle_pedido(request, pedido_id):
    pedido = get_object_or_404(Pedido.objects.select_related('usuario', 'direccion').prefetch_related('detalles__presentacion__producto'), id=pedido_id)
    return render(request, 'admin/detalle_pedido.html', {'pedido': pedido})


@requiere_admin
def admin_cambiar_estado_pedido(request, pedido_id):
    pedido = get_object_or_404(Pedido, id=pedido_id)
    if request.method == 'POST':
        estado = request.POST.get('estado_pedido')
        if estado in dict(Pedido.ESTADOS):
            pedido.estado_pedido = estado
            pedido.save()
            messages.success(request, 'Estado actualizado.')
    return redirect('admin_detalle_pedido', pedido_id=pedido_id)


@requiere_admin
def admin_servicios(request):
    servicios = ServicioSolicitado.objects.select_related('usuario').order_by('-fecha_registro')
    detalles = DetalleServicio.objects.select_related('servicio', 'servicio__usuario').order_by('-fecha')
    return render(request, 'admin/servicios.html', {
        'servicios': servicios,
        'detalles': detalles,
    })


@requiere_admin
def admin_usuarios(request):
    usuarios = Usuario.objects.order_by('-fecha_registro')
    return render(request, 'admin/listado_modelo.html', {
        'config': {
            'titulo': 'Usuarios registrados',
            'campos_listado': ['email', 'nombre', 'apellido', 'fecha_registro', 'es_admin'],
        },
        'objetos': usuarios,
        'clave': 'usuarios',
        'es_usuarios': True,
    })


@requiere_admin
def admin_perfil_usuario(request, usuario_id):
    usuario = get_object_or_404(Usuario, id=usuario_id)
    pedidos = usuario.pedidos.select_related('direccion').order_by('-fecha_pedido')
    servicios = usuario.servicios.order_by('-fecha_registro')
    direcciones = usuario.direcciones.all()
    return render(request, 'admin/perfil_usuario.html', {
        'usuario': usuario,
        'pedidos': pedidos,
        'servicios': servicios,
        'direcciones': direcciones,
    })