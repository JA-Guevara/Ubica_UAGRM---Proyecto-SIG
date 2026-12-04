(function () {
    var clave = 'ubica-tema';

    function temaActual() {
        return document.documentElement.getAttribute('data-theme') || 'light';
    }

    function actualizarBoton() {
        var boton = document.querySelector('[data-accion="tema"]');
        if (!boton) return;
        var oscuro = temaActual() === 'dark';
        boton.setAttribute(
            'aria-label',
            oscuro ? 'Cambiar a tema claro' : 'Cambiar a tema oscuro'
        );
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
