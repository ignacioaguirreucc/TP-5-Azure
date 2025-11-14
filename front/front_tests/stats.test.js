// front_tests/stats.test.js
const { calcularEstadisticas } = require('./stats');

describe('calcularEstadisticas', () => {

  test('sin tareas devuelve todo en 0', () => {
    const res = calcularEstadisticas([]);
    expect(res.total).toBe(0);
    expect(res.completadas).toBe(0);
    expect(res.pendientes).toBe(0);
    expect(res.porcentaje).toBe(0);
  });

  test('calcula bien totales, pendientes y porcentaje', () => {
    const tareas = [
      { completada: true },
      { completada: false },
      { completada: true },
    ];

    const res = calcularEstadisticas(tareas);

    expect(res.total).toBe(3);
    expect(res.completadas).toBe(2);
    expect(res.pendientes).toBe(1);
    // 2/3 = 66.666..., redondeado a 66.67
    expect(res.porcentaje).toBeCloseTo(66.67, 2);
  });

  test('cuando todas las tareas están completadas, porcentaje es 100', () => {
    const tareas = [
      { completada: true },
      { completada: true },
    ];

    const res = calcularEstadisticas(tareas);

    expect(res.total).toBe(2);
    expect(res.completadas).toBe(2);
    expect(res.pendientes).toBe(0);
    expect(res.porcentaje).toBe(100);
  });

});
