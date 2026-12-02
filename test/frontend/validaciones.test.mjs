import test from 'node:test';
import assert from 'node:assert/strict';
import {
  LIMITES_CAMPOS,
  formatearRut,
  validarRutChileno,
  limpiarTelefono,
  validarTelefonoNumerico,
  limpiarPatente,
  separarYValidarNombreCompleto,
} from '../../Frontend/src/utils/validaciones.js';

test('formatearRut respeta máximo 12 caracteres formateados al escribir y al pegar con +1 carácter', () => {
  // Exacto: 8 dígitos + DV (9 útiles -> 12 con puntos y guion)
  const exacto = formatearRut('123456785');
  assert.equal(exacto, '12.345.678-5');
  assert.equal(exacto.length, LIMITES_CAMPOS.cliente.rut);
  assert.equal(validarRutChileno(exacto).valido, true);

  // Pegado con +1 carácter adicional (10 dígitos o texto extra) -> no supera 12 chars
  const pegadoExtra = formatearRut('1234567859');
  assert.equal(pegadoExtra, '12.345.678-5');
  assert.equal(pegadoExtra.length, 12);

  const pegadoFormateadoExtra = formatearRut('12.345.678-59');
  assert.equal(pegadoFormateadoExtra, '12.345.678-5');
  assert.equal(pegadoFormateadoExtra.length, 12);
});

test('limpiarTelefono respeta máximo 15 dígitos al escribir y pegar con +1 carácter', () => {
  const exacto = limpiarTelefono('9'.repeat(15));
  assert.equal(exacto.length, LIMITES_CAMPOS.cliente.telefono);
  assert.equal(validarTelefonoNumerico(exacto).valido, true);

  // Con +1 dígito o con símbolo '+' y 15 dígitos -> recorta a 15 dígitos puros
  const pegadoExtra = limpiarTelefono('9'.repeat(16));
  assert.equal(pegadoExtra.length, 15);
  assert.equal(limpiarTelefono('+' + '9'.repeat(15)).length, 15);
});

test('limpiarPatente respeta máximo 8 alfanuméricos al escribir y pegar con guiones o +1 carácter', () => {
  assert.equal(limpiarPatente('ghkl-45'), 'GHKL45');
  assert.equal(limpiarPatente('abcd1234').length, LIMITES_CAMPOS.vehiculo.patente);
  assert.equal(limpiarPatente('abcd12345'), 'ABCD1234');
  assert.equal(limpiarPatente('abcd12345').length, 8);
});

test('separarYValidarNombreCompleto respeta 100 chars en nombre y 100 en apellido (Nueva OT)', () => {
  // Exacto: 100 + espacio + 100 = 201 chars -> válido
  const ok = separarYValidarNombreCompleto(`${'N'.repeat(100)} ${'A'.repeat(100)}`);
  assert.equal(ok.valido, true);
  assert.equal(ok.nombre.length, 100);
  assert.equal(ok.apellido.length, 100);

  // Nombre con 101 chars (+1) -> rechazado
  const nombreLargo = separarYValidarNombreCompleto(`${'N'.repeat(101)} Perez`);
  assert.equal(nombreLargo.valido, false);

  // Apellido con 101 chars (+1) -> rechazado
  const apellidoLargo = separarYValidarNombreCompleto(`Juan ${'A'.repeat(101)}`);
  assert.equal(apellidoLargo.valido, false);
});

test('validarRutChileno rechaza RUTs con cuerpo de un solo dígito repetido igual que el backend', () => {
  for (const rutInvalido of ['00.000.000-0', '0.000.000-0', '11.111.111-1', '22.222.222-2']) {
    const res = validarRutChileno(rutInvalido);
    assert.equal(res.valido, false, `Debió rechazar ${rutInvalido}`);
  }
  assert.equal(validarRutChileno('12.345.678-5').valido, true);
  assert.equal(validarRutChileno('12345678-5').valido, true);
});
