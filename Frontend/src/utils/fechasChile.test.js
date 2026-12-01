import test from 'node:test';
import assert from 'node:assert/strict';
import {
  cumpleFiltroFechaChile,
  esRangoFechasInvertido,
  obtenerEtiquetaPeriodo,
  obtenerPartesFechaChile,
} from './fechasChile.js';

test('filtra correctamente Hoy, Esta semana, Este mes y Todas las fechas en hora de Chile', () => {
  // Miércoles 15 de julio de 2026, 15:00 CLT (invierno Chile UTC-4 -> 19:00 UTC)
  const ahora = new Date('2026-07-15T19:00:00Z');
  assert.deepEqual(obtenerPartesFechaChile(ahora), { year: 2026, month: 7, day: 15 });

  const ordenes = [
    { numero: 1, fecha_ingreso: '2026-07-15', estado: 'ING' }, // Hoy (miércoles)
    { numero: 2, fecha_ingreso: '2026-07-13', estado: 'REP' }, // Esta semana (lunes)
    { numero: 3, fecha_ingreso: '2026-07-12', estado: 'LST' }, // Semana anterior (domingo), mismo mes
    { numero: 4, fecha_ingreso: '2026-06-28', estado: 'ENT' }, // Mes anterior
  ];

  const hoy = ordenes.filter((o) => cumpleFiltroFechaChile(o.fecha_ingreso, 'hoy', ahora));
  assert.deepEqual(hoy.map((o) => o.numero), [1]);

  const semana = ordenes.filter((o) => cumpleFiltroFechaChile(o.fecha_ingreso, 'semana', ahora));
  assert.deepEqual(semana.map((o) => o.numero), [1, 2]);

  const mes = ordenes.filter((o) => cumpleFiltroFechaChile(o.fecha_ingreso, 'mes', ahora));
  assert.deepEqual(mes.map((o) => o.numero), [1, 2, 3]);

  const todas = ordenes.filter((o) => cumpleFiltroFechaChile(o.fecha_ingreso, 'todas', ahora));
  assert.deepEqual(todas.map((o) => o.numero), [1, 2, 3, 4]);
});

test('respeta el cambio de semana exacto en hora de Chile (domingo 23:30 CLT vs lunes 00:30 CLT)', () => {
  // Domingo 29 nov 2026 23:30 CLT (verano UTC-3 -> 2026-11-30T02:30:00Z)
  const domingoNocheChile = new Date('2026-11-30T02:30:00Z');
  assert.deepEqual(obtenerPartesFechaChile(domingoNocheChile), { year: 2026, month: 11, day: 29 });

  // Lunes 30 nov 2026 00:30 CLT (verano UTC-3 -> 2026-11-30T03:30:00Z)
  const lunesMadrugadaChile = new Date('2026-11-30T03:30:00Z');
  assert.deepEqual(obtenerPartesFechaChile(lunesMadrugadaChile), { year: 2026, month: 11, day: 30 });

  // A las 23:30 CLT del domingo 29, el lunes 23 y domingo 29 pertenecen a "Esta semana"
  assert.equal(cumpleFiltroFechaChile('2026-11-23', 'semana', domingoNocheChile), true);
  assert.equal(cumpleFiltroFechaChile('2026-11-29', 'semana', domingoNocheChile), true);
  assert.equal(cumpleFiltroFechaChile('2026-11-22', 'semana', domingoNocheChile), false);
  assert.equal(cumpleFiltroFechaChile('2026-11-29', 'hoy', domingoNocheChile), true);

  // 1 hora después (lunes 30 a las 00:30 CLT), domingo 29 ya quedó en la semana anterior
  assert.equal(cumpleFiltroFechaChile('2026-11-29', 'semana', lunesMadrugadaChile), false);
  assert.equal(cumpleFiltroFechaChile('2026-11-30', 'semana', lunesMadrugadaChile), true);
  assert.equal(cumpleFiltroFechaChile('2026-11-30', 'hoy', lunesMadrugadaChile), true);
});

test('maneja semana que cruza cambio de mes y período vacío correctamente', () => {
  // Martes 1 de diciembre de 2026, 12:00 CLT -> semana lun 30 nov .. dom 6 dic; mes dic 2026
  const martesDic = new Date('2026-12-01T15:00:00Z');

  // Lunes 30 nov está en "Esta semana", pero NO en "Este mes" ni en "Hoy"
  assert.equal(cumpleFiltroFechaChile('2026-11-30', 'semana', martesDic), true);
  assert.equal(cumpleFiltroFechaChile('2026-11-30', 'mes', martesDic), false);
  assert.equal(cumpleFiltroFechaChile('2026-11-30', 'hoy', martesDic), false);

  // Período vacío: solo hay órdenes de noviembre anterior y sin fecha
  const ordenesAntiguas = [
    { numero: 10, fecha_ingreso: '2026-10-15' },
    { numero: 11, fecha_ingreso: '' },
  ];
  assert.deepEqual(
    ordenesAntiguas.filter((o) => cumpleFiltroFechaChile(o.fecha_ingreso, 'hoy', martesDic)),
    []
  );
  assert.deepEqual(
    ordenesAntiguas.filter((o) => cumpleFiltroFechaChile(o.fecha_ingreso, 'semana', martesDic)),
    []
  );
  assert.deepEqual(
    ordenesAntiguas.filter((o) => cumpleFiltroFechaChile(o.fecha_ingreso, 'mes', martesDic)),
    []
  );
  assert.equal(
    ordenesAntiguas.filter((o) => cumpleFiltroFechaChile(o.fecha_ingreso, 'todas', martesDic)).length,
    2
  );
});

test('filtra correctamente Semana anterior, Mes específico y Rango de fechas (exacto, intervalo e invertido)', () => {
  // Martes 1 de diciembre de 2026 -> semana actual lun 30 nov..dom 6 dic; semana anterior lun 23 nov..dom 29 nov
  const martesDic = new Date('2026-12-01T15:00:00Z');
  const ordenes = [
    { numero: 1, fecha_ingreso: '2026-12-01' }, // Hoy / Dic
    { numero: 2, fecha_ingreso: '2026-11-30' }, // Esta semana / Nov
    { numero: 3, fecha_ingreso: '2026-11-24' }, // Semana anterior / Nov
    { numero: 4, fecha_ingreso: '2026-11-10' }, // Nov (antes de semana anterior)
    { numero: 5, fecha_ingreso: '2026-10-15' }, // Oct
  ];

  // Semana anterior (23 nov .. 29 nov)
  const semAnt = ordenes.filter((o) =>
    cumpleFiltroFechaChile(o.fecha_ingreso, { tipo: 'semana_anterior' }, martesDic)
  );
  assert.deepEqual(semAnt.map((o) => o.numero), [3]);

  // Mes específico: noviembre 2026
  const nov = ordenes.filter((o) =>
    cumpleFiltroFechaChile(o.fecha_ingreso, { tipo: 'mes_especifico', mes: '2026-11' }, martesDic)
  );
  assert.deepEqual(nov.map((o) => o.numero), [2, 3, 4]);
  assert.equal(obtenerEtiquetaPeriodo({ tipo: 'mes_especifico', mes: '2026-11' }), 'Noviembre 2026');

  // Rango: día exacto (2026-11-24)
  const diaExacto = ordenes.filter((o) =>
    cumpleFiltroFechaChile(
      o.fecha_ingreso,
      { tipo: 'rango', desde: '2026-11-24', hasta: '2026-11-24' },
      martesDic
    )
  );
  assert.deepEqual(diaExacto.map((o) => o.numero), [3]);
  assert.equal(
    obtenerEtiquetaPeriodo({ tipo: 'rango', desde: '2026-11-24', hasta: '2026-11-24' }),
    'Día 2026-11-24'
  );

  // Rango: intervalo (2026-11-10 a 2026-11-30)
  const intervalo = ordenes.filter((o) =>
    cumpleFiltroFechaChile(
      o.fecha_ingreso,
      { tipo: 'rango', desde: '2026-11-10', hasta: '2026-11-30' },
      martesDic
    )
  );
  assert.deepEqual(intervalo.map((o) => o.numero), [2, 3, 4]);

  // Rango invertido -> vacío + flag invertido
  const rangoInv = { tipo: 'rango', desde: '2026-12-05', hasta: '2026-11-01' };
  assert.equal(esRangoFechasInvertido(rangoInv), true);
  assert.deepEqual(
    ordenes.filter((o) => cumpleFiltroFechaChile(o.fecha_ingreso, rangoInv, martesDic)),
    []
  );
});
