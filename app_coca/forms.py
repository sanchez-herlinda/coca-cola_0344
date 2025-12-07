from django import forms
from django.contrib.auth.forms import ReadOnlyPasswordHashField
from .models import (
    Usuario, Direccion, Tipo, Subtipo, Marca, Producto, Presentacion,
    DetalleProducto, Promocion, PromocionItem, ServicioSolicitado, DetalleServicio
)


class FormularioRegistro(forms.ModelForm):
    password1 = forms.CharField(label='Contraseña', widget=forms.PasswordInput)
    password2 = forms.CharField(label='Repite la contraseña', widget=forms.PasswordInput)

    class Meta:
        model = Usuario
        fields = ['email', 'nombre', 'apellido', 'nacimiento']

    def clean_password2(self):
        contrasena1 = self.cleaned_data.get('password1')
        contrasena2 = self.cleaned_data.get('password2')
        if contrasena1 != contrasena2:
            raise forms.ValidationError('Las contraseñas no coinciden')
        return contrasena2

    def save(self, commit=True):
        usuario = super().save(commit=False)
        usuario.set_password(self.cleaned_data['password1'])
        if commit:
            usuario.save()
        return usuario


class FormularioUsuarioAdmin(forms.ModelForm):
    password = ReadOnlyPasswordHashField(label='Contraseña')

    class Meta:
        model = Usuario
        fields = ['email', 'nombre', 'apellido', 'nacimiento', 'es_activo', 'es_admin', 'password']


class FormularioLogin(forms.Form):
    email = forms.EmailField(label='Correo')
    password = forms.CharField(label='Contraseña', widget=forms.PasswordInput)


class FormularioDireccion(forms.ModelForm):
    class Meta:
        model = Direccion
        fields = ['calle', 'colonia', 'codigo_postal', 'ciudad', 'numero']


class FormularioDetalleProducto(forms.ModelForm):
    class Meta:
        model = DetalleProducto
        fields = ['contenido_neto', 'sabor', 'material_envase']


class FormularioTipo(forms.ModelForm):
    class Meta:
        model = Tipo
        fields = ['nombre']


class FormularioSubtipo(forms.ModelForm):
    class Meta:
        model = Subtipo
        fields = ['tipo', 'nombre']


class FormularioMarca(forms.ModelForm):
    class Meta:
        model = Marca
        fields = ['nombre']


class FormularioProducto(forms.ModelForm):
    class Meta:
        model = Producto
        fields = ['nombre', 'es_retornable', 'marca', 'subtipo', 'descripcion', 'imagen']


class FormularioPresentacion(forms.ModelForm):
    class Meta:
        model = Presentacion
        fields = ['producto', 'detalle_producto', 'nombre_presentacion', 'precio_base', 'stock']


class FormularioPromocion(forms.ModelForm):
    class Meta:
        model = Promocion
        fields = ['nombre', 'fecha_inicio', 'fecha_fin']


class FormularioPromocionItem(forms.ModelForm):
    class Meta:
        model = PromocionItem
        fields = ['promocion', 'presentacion', 'cantidad_minima']


class FormularioServicio(forms.ModelForm):
    class Meta:
        model = ServicioSolicitado
        fields = ['usuario', 'titulo', 'descripcion', 'estado']


class FormularioDetalleServicio(forms.ModelForm):
    class Meta:
        model = DetalleServicio
        fields = ['servicio', 'comentario']


class FormularioCheckout(forms.Form):
    metodo_pago = forms.ChoiceField(
        choices=[('paypal', 'PayPal'), ('tarjeta', 'Tarjeta')],
        widget=forms.RadioSelect, label='Método de pago'
    )
    direccion_existente = forms.ModelChoiceField(
        queryset=Direccion.objects.none(), required=False,
        label='Elige una dirección guardada'
    )
    usar_nueva = forms.BooleanField(required=False, label='Registrar nueva dirección')
    calle = forms.CharField(required=False, label='Calle')
    colonia = forms.CharField(required=False, label='Colonia')
    codigo_postal = forms.CharField(required=False, label='Código postal')
    ciudad = forms.CharField(required=False, label='Ciudad')
    numero = forms.CharField(required=False, label='Número')
    correo_paypal = forms.EmailField(required=False, label='Correo PayPal')
    nombre_tarjeta = forms.CharField(required=False, label='Titular de la tarjeta')
    numero_tarjeta = forms.CharField(required=False, label='Número de tarjeta')
    mes_vencimiento = forms.CharField(required=False, label='Mes')
    anio_vencimiento = forms.CharField(required=False, label='Año')
    codigo_seguridad = forms.CharField(required=False, label='CVC')

    def __init__(self, *args, **kwargs):
        usuario = kwargs.pop('usuario')
        super().__init__(*args, **kwargs)
        self.fields['direccion_existente'].queryset = usuario.direcciones.all()

    def clean(self):
        datos = super().clean()
        metodo = datos.get('metodo_pago')
        usar_nueva = datos.get('usar_nueva')
        direccion = datos.get('direccion_existente')

        if not usar_nueva and not direccion:
            raise forms.ValidationError('Selecciona una dirección guardada o captura una nueva.')

        if metodo == 'paypal':
            if not datos.get('correo_paypal'):
                self.add_error('correo_paypal', 'Ingresa tu correo de PayPal.')
        else:
            campos_tarjeta = ['nombre_tarjeta', 'numero_tarjeta', 'mes_vencimiento', 'anio_vencimiento', 'codigo_seguridad']
            for campo in campos_tarjeta:
                if not datos.get(campo):
                    self.add_error(campo, 'Campo obligatorio para pago con tarjeta.')

        if usar_nueva:
            campos_dir = ['calle', 'colonia', 'codigo_postal', 'ciudad', 'numero']
            for campo in campos_dir:
                if not datos.get(campo):
                    self.add_error(campo, 'Completa todos los datos de la dirección nueva.')

        return datos