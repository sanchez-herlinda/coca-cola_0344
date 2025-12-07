from django.urls import path
from . import views

urlpatterns = [
    path('', views.inicio, name='inicio'),
    path('promociones/', views.promociones, name='promociones'),
    path('productos/', views.productos, name='productos'),
    path('productos/subtipo/<int:subtipo_id>/', views.productos_por_subtipo, name='productos_subtipo'),
    path('productos/marca/<int:marca_id>/', views.productos_por_marca, name='productos_marca'),
    path('producto/<int:presentacion_id>/', views.detalle_producto, name='detalle_producto'),

    path('carrito/', views.ver_carrito, name='ver_carrito'),
    path('carrito/agregar/<int:presentacion_id>/', views.agregar_al_carrito, name='agregar_carrito'),
    path('carrito/actualizar/<int:presentacion_id>/', views.actualizar_carrito, name='actualizar_carrito'),
    path('carrito/eliminar/<int:presentacion_id>/', views.eliminar_del_carrito, name='eliminar_carrito'),
    path('checkout/', views.checkout, name='checkout'),

    path('iniciar-sesion/', views.iniciar_sesion, name='iniciar_sesion'),
    path('cerrar-sesion/', views.cerrar_sesion, name='cerrar_sesion'),
    path('registro/', views.registro, name='registro'),
    path('perfil/', views.perfil, name='perfil'),
    path('perfil/pedido/<int:pedido_id>/', views.detalle_pedido_usuario, name='detalle_pedido_usuario'),

    # Panel administrador
    path('panel/admin/', views.panel_admin, name='panel_admin'),
    path('panel/admin/modelo/<str:clave>/', views.admin_listado_modelo, name='admin_listado_modelo'),
    path('panel/admin/modelo/<str:clave>/nuevo/', views.admin_crear_modelo, name='admin_crear_modelo'),
    path('panel/admin/modelo/<str:clave>/<int:obj_id>/editar/', views.admin_editar_modelo, name='admin_editar_modelo'),
    path('panel/admin/modelo/<str:clave>/<int:obj_id>/eliminar/', views.admin_eliminar_modelo, name='admin_eliminar_modelo'),

    path('panel/admin/pedidos/', views.admin_pedidos, name='admin_pedidos'),
    path('panel/admin/pedidos/<int:pedido_id>/', views.admin_detalle_pedido, name='admin_detalle_pedido'),
    path('panel/admin/pedidos/<int:pedido_id>/estado/', views.admin_cambiar_estado_pedido, name='admin_cambiar_estado_pedido'),

    path('panel/admin/servicios/', views.admin_servicios, name='admin_servicios'),
    path('panel/admin/usuarios/', views.admin_usuarios, name='admin_usuarios'),
    path('panel/admin/usuarios/<int:usuario_id>/', views.admin_perfil_usuario, name='admin_perfil_usuario'),
]