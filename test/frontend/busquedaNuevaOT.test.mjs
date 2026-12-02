import test from 'node:test';
import assert from 'node:assert/strict';

import {
  pareceRut,
  parecePatente,
  construirPrefillCliente,
  construirPrefillVehiculo,
  calcularTotalPaginas,
} from '../../Frontend/src/utils/busquedaNuevaOT.js';

test('pareceRut distingue búsquedas por RUT frente a búsquedas por nombre', () => {
  assert.equal(pareceRut('15234567-4'), true);
  assert.equal(pareceRut('15.234.567-4'), true);
  assert.equal(pareceRut('11223344K'), true);
  assert.equal(pareceRut('María González'), false);
  assert.equal(pareceRut('Kramm'), false);
});

test('parecePatente distingue patentes frente a marcas o modelos', () => {
  assert.equal(parecePatente('GHKL45'), true);
  assert.equal(parecePatente('GHKL-45'), true);
  assert.equal(parecePatente('AA1000'), true);
  assert.equal(parecePatente('Toyota'), false);
  assert.equal(parecePatente('Toyota Hilux'), false);
});

test('construirPrefillCliente conserva el resto de la OT al activar Crear cliente', () => {
  const formBase = {
    nombreCompleto: '',
    rut: '',
    telefono: '',
    email: '',
    patente: 'GHKL45',
    motivoIngreso: 'Ruido en frenos delanteros',
    mecanicoId: '4',
  };

  const conNombre = construirPrefillCliente('Camila Paredes', formBase);
  assert.equal(conNombre.nombreCompleto, 'Camila Paredes');
  assert.equal(conNombre.rut, '');
  assert.equal(conNombre.motivoIngreso, 'Ruido en frenos delanteros');
  assert.equal(conNombre.patente, 'GHKL45');

  const conRut = construirPrefillCliente('198765432', formBase);
  assert.equal(conRut.rut, '19.876.543-2');
  assert.equal(conRut.nombreCompleto, '');
  assert.equal(conRut.mecanicoId, '4');
});

test('construirPrefillVehiculo conserva cliente y motivo al activar Registrar vehículo', () => {
  const formBase = {
    nombreCompleto: 'María González',
    rut: '12.345.678-5',
    patente: '',
    marca: '',
    modelo: '',
    motivoIngreso: 'Cambio de embrague',
  };

  const conPatente = construirPrefillVehiculo('abcd-12', formBase);
  assert.equal(conPatente.patente, 'ABCD12');
  assert.equal(conPatente.marca, '');
  assert.equal(conPatente.nombreCompleto, 'María González');
  assert.equal(conPatente.motivoIngreso, 'Cambio de embrague');

  const conMarca = construirPrefillVehiculo('Mazda', formBase);
  assert.equal(conMarca.marca, 'Mazda');
  assert.equal(conMarca.patente, '');
  assert.equal(conMarca.rut, '12.345.678-5');
});

test('calcularTotalPaginas calcula correctamente las páginas disponibles', () => {
  assert.equal(calcularTotalPaginas(0, 6), 1);
  assert.equal(calcularTotalPaginas(6, 6), 1);
  assert.equal(calcularTotalPaginas(7, 6), 2);
  assert.equal(calcularTotalPaginas(13, 6), 3);
});
