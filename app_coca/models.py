from django.db import models
from django.contrib.auth.models import AbstractBaseUser, PermissionsMixin, BaseUserManager
from django.utils import timezone
from decimal import Decimal


class UsuarioManager(BaseUserManager):
    def create_user(self, email, nombre='', apellido='', password=None, **extra_fields):
        if not email:
            raise ValueError('El correo es obligatorio')
        email = self.normalize_email(email)
        usuario = self.model(email=email, nombre=nombre, apellido=apellido, **extra_fields)
        usuario.set_password(password)
        usuario.save(using=self._db)
        return usuario

    def create_superuser(self, email, nombre='', apellido='', password=None, **extra_fields):
        extra_fields.setdefault('es_admin', True)
        extra_fields.setdefault('is_staff', True)
        extra_fields.setdefault('is_superuser', True)
        return self.create_user(email, nombre, apellido, password, **extra_fields)


class Usuario(AbstractBaseUser, PermissionsMixin):
    email = models.EmailField(unique=True)
    nombre = models.CharField(max_length=120, blank=True)
    apellido = models.CharField(max_length=120, blank=True)
    nacimiento = models.DateField(null=True, blank=True)
    es_activo = models.BooleanField(default=True)
    es_admin = models.BooleanField(default=False)
    is_staff = models.BooleanField(default=False)
    fecha_registro = models.DateTimeField(default=timezone.now)

    USERNAME_FIELD = 'email'
    REQUIRED_FIELDS = ['nombre', 'apellido']

    objects = UsuarioManager()

    def __str__(self):
        return self.email

    def get_full_name(self):
        return f'{self.nombre} {self.apellido}'.strip()

    def get_short_name(self):
        return self.nombre or self.email


class Direccion(models.Model):
    usuario = models.ForeignKey(Usuario, related_name='direcciones', on_delete=models.CASCADE)
    calle = models.CharField(max_length=150)
    colonia = models.CharField(max_length=120)
    codigo_postal = models.CharField(max_length=10)
    ciudad = models.CharField(max_length=120)
    numero = models.CharField(max_length=20)

    def __str__(self):
        return f'{self.calle} #{self.numero}, {self.colonia}, {self.ciudad}'


class Tipo(models.Model):
    nombre = models.CharField(max_length=120)

    def __str__(self):
        return self.nombre


class Marca(models.Model):
    nombre = models.CharField(max_length=120)

    def __str__(self):
        return self.nombre


class Subtipo(models.Model):
    nombre = models.CharField(max_length=120)
    tipo = models.ForeignKey(Tipo, related_name='subtipos', on_delete=models.CASCADE)

    def __str__(self):
        return f'{self.tipo.nombre} - {self.nombre}'


class DetalleProducto(models.Model):
    contenido_neto = models.CharField(max_length=80)
    sabor = models.CharField(max_length=80, blank=True)
    material_envase = models.CharField(max_length=80, blank=True)

    def __str__(self):
        return f'{self.contenido_neto} {self.sabor}'


class Producto(models.Model):
    nombre = models.CharField(max_length=180)
    es_retornable = models.BooleanField(default=False)
    marca = models.ForeignKey(Marca, related_name='productos', on_delete=models.CASCADE)
    subtipo = models.ForeignKey(Subtipo, related_name='productos', on_delete=models.CASCADE)
    descripcion = models.TextField(blank=True)
    imagen = models.URLField(blank=True)

    def __str__(self):
        return self.nombre


class Presentacion(models.Model):
    nombre_presentacion = models.CharField(max_length=100)
    precio_base = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal('0.00'))
    stock = models.PositiveIntegerField(default=0)
    producto = models.ForeignKey(Producto, related_name='presentaciones', on_delete=models.CASCADE)
    detalle_producto = models.ForeignKey(DetalleProducto, related_name='presentaciones', on_delete=models.CASCADE)

    def __str__(self):
        return f'{self.producto.nombre} - {self.nombre_presentacion}'


class Promocion(models.Model):
    nombre = models.CharField(max_length=150)
    fecha_inicio = models.DateField()
    fecha_fin = models.DateField()

    def __str__(self):
        return self.nombre

    @property
    def esta_activa(self):
        hoy = timezone.localdate()
        return self.fecha_inicio <= hoy <= self.fecha_fin


class PromocionItem(models.Model):
    promocion = models.ForeignKey(Promocion, related_name='items', on_delete=models.CASCADE)
    presentacion = models.ForeignKey(Presentacion, related_name='promociones', on_delete=models.CASCADE)
    cantidad_minima = models.PositiveIntegerField(default=1)

    def __str__(self):
        return f'{self.promocion.nombre} - {self.presentacion}'


class Pedido(models.Model):
    ESTADOS = [
        ('pendiente', 'Pendiente'),
        ('pagado', 'Pagado'),
        ('en_proceso', 'En proceso'),
        ('enviado', 'Enviado'),
        ('entregado', 'Entregado'),
        ('cancelado', 'Cancelado'),
    ]
    METODOS = [
        ('paypal', 'PayPal'),
        ('tarjeta', 'Tarjeta'),
    ]

    usuario = models.ForeignKey(Usuario, related_name='pedidos', on_delete=models.CASCADE)
    direccion = models.ForeignKey(Direccion, related_name='pedidos', on_delete=models.PROTECT)
    fecha_pedido = models.DateTimeField(default=timezone.now)
    estado_pedido = models.CharField(max_length=20, choices=ESTADOS, default='pendiente')
    total = models.DecimalField(max_digits=10, decimal_places=2)
    metodo_pago = models.CharField(max_length=20, choices=METODOS)

    def __str__(self):
        return f'Pedido #{self.id} - {self.usuario.email}'


class DetallePedido(models.Model):
    pedido = models.ForeignKey(Pedido, related_name='detalles', on_delete=models.CASCADE)
    presentacion = models.ForeignKey(Presentacion, related_name='detalles_pedidos', on_delete=models.PROTECT)
    cantidad = models.PositiveIntegerField()
    precio_unitario = models.DecimalField(max_digits=10, decimal_places=2)

    def subtotal(self):
        return self.cantidad * self.precio_unitario

    def __str__(self):
        return f'{self.presentacion} x {self.cantidad}'


class ServicioSolicitado(models.Model):
    ESTADOS = [
        ('nuevo', 'Nuevo'),
        ('proceso', 'En proceso'),
        ('terminado', 'Terminado'),
        ('cancelado', 'Cancelado'),
    ]
    usuario = models.ForeignKey(Usuario, related_name='servicios', on_delete=models.CASCADE)
    titulo = models.CharField(max_length=150)
    descripcion = models.TextField()
    estado = models.CharField(max_length=20, choices=ESTADOS, default='nuevo')
    fecha_registro = models.DateTimeField(default=timezone.now)

    def __str__(self):
        return f'{self.titulo} - {self.usuario.email}'


class DetalleServicio(models.Model):
    servicio = models.ForeignKey(ServicioSolicitado, related_name='detalles', on_delete=models.CASCADE)
    comentario = models.TextField()
    fecha = models.DateTimeField(default=timezone.now)

    def __str__(self):
        return f'Detalle {self.id} - {self.servicio.titulo}'