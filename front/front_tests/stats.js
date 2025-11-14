// front_tests/stats.js

function calcularEstadisticas(tareas) {
  const total = tareas.length;
  const completadas = tareas.filter(t => t.completada).length;
  const pendientes = total - completadas;
  const porcentaje = total === 0 ? 0 : Number(((completadas * 100) / total).toFixed(2));

  return { total, completadas, pendientes, porcentaje };
}

// Exportar para Jest (Node)
if (typeof module !== 'undefined') {
  module.exports = { calcularEstadisticas };
}
