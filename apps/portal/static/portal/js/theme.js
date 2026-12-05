(function () {
    var clave = 'ubica-tema';

    function temaActual() {
        return document.documentElement.getAttribute('data-theme') || 'light';
    }

    function actualizarBoton() {
        var oscuro = temaActual() === 'dark';
        document.querySelectorAll('[data-accion="tema"]').forEach(function (boton) {
            var etiqueta = oscuro ? 'Cambiar a tema claro' : 'Cambiar a tema oscuro';
            boton.setAttribute('aria-label', etiqueta);
            boton.setAttribute('title', etiqueta);
            boton.setAttribute('aria-pressed', oscuro ? 'true' : 'false');
            var ico = boton.querySelector('span');
            if (ico) ico.textContent = oscuro ? '☀' : '☾';
        });
    }

    actualizarBoton();
    document.querySelectorAll('[data-accion="tema"]').forEach(function (boton) {
        boton.addEventListener('click', function () {
            var siguiente = temaActual() === 'dark' ? 'light' : 'dark';
            document.documentElement.setAttribute('data-theme', siguiente);
            try {
                localStorage.setItem(clave, siguiente);
            } catch (error) {}
            actualizarBoton();
        });
    });
}());
