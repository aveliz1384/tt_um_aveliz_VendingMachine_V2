# SPDX-FileCopyrightText: © 2024 Tiny Tapeout
# SPDX-License-Identifier: Apache-2.0

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import ClockCycles, RisingEdge, Timer

# ---- Mapa de pines ----
SENSOR_ENTRADA = 0
SENSOR_SALIDA  = 1
DIR_ENTRADA    = 2
COLOR_SHIFT    = 3

PASOS_ESPERADOS = 400          # 2 vueltas * 200
CICLOS_POR_PASO = 12           # VELOCIDAD = 5 -> (5+1)*2
TIMEOUT_CICLOS  = PASOS_ESPERADOS * CICLOS_POR_PASO + 500


def set_inputs(dut, s_in=0, s_out=0, direc=0, color=0):
    dut.ui_in.value = ((s_in << SENSOR_ENTRADA) | (s_out << SENSOR_SALIDA)
                       | (direc << DIR_ENTRADA) | (color << COLOR_SHIFT))


def get_outputs(dut):
    uo, uio = int(dut.uo_out.value), int(dut.uio_out.value)
    return {
        "paso1": (uo >> 0) & 1, "paso2": (uo >> 1) & 1, "paso3": (uo >> 2) & 1,
        "dir1":  (uo >> 3) & 1, "dir2":  (uo >> 4) & 1, "dir3":  (uo >> 5) & 1,
        "led":   (uo >> 6) & 1,
        "ocupado1": (uo >> 7) & 1,
        "ocupado2": (uio >> 0) & 1,
        "ocupado3": (uio >> 1) & 1,
    }


async def reset(dut):
    # cocotb 1.x: Clock(dut.clk, 10, units="ns") ; cocotb 2.x: unit="ns"
    cocotb.start_soon(Clock(dut.clk, 10, unit="ns").start())
    dut.ena.value = 1
    dut.uio_in.value = 0
    set_inputs(dut)
    dut.rst_n.value = 0
    await ClockCycles(dut.clk, 3)
    dut.rst_n.value = 1
    await ClockCycles(dut.clk, 2)      # RESET -> ESPERA


async def disparar(dut, color, direc):
    """Pulso de 1 ciclo en sensor_entrada con color y dirección estables."""
    set_inputs(dut, color=color, direc=direc)
    await ClockCycles(dut.clk, 2)
    set_inputs(dut, s_in=1, color=color, direc=direc)
    await ClockCycles(dut.clk, 1)
    set_inputs(dut, s_in=0, color=color, direc=direc)


async def pulso_salida(dut, color=0, direc=0, s_in=0):
    set_inputs(dut, s_in=s_in, s_out=1, color=color, direc=direc)
    await ClockCycles(dut.clk, 1)
    set_inputs(dut, s_in=s_in, s_out=0, color=color, direc=direc)
    await ClockCycles(dut.clk, 2)


async def esperar_arranque(dut, m, max_ciclos=10):
    for _ in range(max_ciclos):
        await RisingEdge(dut.clk)
        if get_outputs(dut)[f"ocupado{m}"]:
            return
    assert False, f"ocupado{m} nunca se activó"


async def contar_pasos(dut, m, esperados_off):
    """Cuenta flancos de subida de paso_m hasta que ocupado_m baje.
    Verifica que los demás motores permanezcan parados."""
    flancos, prev, ciclos = 0, 0, 0
    while get_outputs(dut)[f"ocupado{m}"]:
        await RisingEdge(dut.clk)
        o = get_outputs(dut)
        for k in esperados_off:
            assert o[f"ocupado{k}"] == 0, f"motor {k} se activó por error"
            assert o[f"paso{k}"] == 0, f"motor {k} generó pasos por error"
        if o[f"paso{m}"] and not prev:
            flancos += 1
        prev = o[f"paso{m}"]
        ciclos += 1
        assert ciclos < TIMEOUT_CICLOS, "timeout esperando fin de movimiento"
    return flancos, ciclos


@cocotb.test()
async def test_reset(dut):
    await reset(dut)
    o = get_outputs(dut)
    assert all(v == 0 for v in o.values()), f"Salidas no nulas tras reset: {o}"
    assert dut.uio_oe.value == 0b00000011


@cocotb.test()
async def test_motor_por_color(dut):
    """color 00/01/10 -> motor 1/2/3, 400 pasos, dirección = dir_entrada."""
    for color, m in ((0b00, 1), (0b01, 2), (0b10, 3)):
        for direc in (0, 1):
            await reset(dut)
            await disparar(dut, color, direc)
            await esperar_arranque(dut, m)

            assert get_outputs(dut)[f"dir{m}"] == direc

            otros = [k for k in (1, 2, 3) if k != m]
            flancos, ciclos = await contar_pasos(dut, m, otros)

            dut._log.info(f"motor {m} dir={direc}: {flancos} pasos en {ciclos} ciclos")
            assert flancos == PASOS_ESPERADOS
            assert abs(ciclos - PASOS_ESPERADOS * CICLOS_POR_PASO) < 50


@cocotb.test()
async def test_color_11_ningun_motor(dut):
    await reset(dut)
    await disparar(dut, 0b11, 0)
    for _ in range(100):
        await RisingEdge(dut.clk)
        o = get_outputs(dut)
        assert o["ocupado1"] == o["ocupado2"] == o["ocupado3"] == 0
        assert o["paso1"] == o["paso2"] == o["paso3"] == 0


@cocotb.test()
async def test_led_y_vuelta_a_espera(dut):
    """led = sensor_salida solo en EXITO; luego vuelve a ESPERA y acepta otro disparo."""
    await reset(dut)

    # En ESPERA, sensor_salida no debe encender el led
    set_inputs(dut, s_out=1)
    await Timer(1, unit="ns")
    assert get_outputs(dut)["led"] == 0
    set_inputs(dut, s_out=0)
    await ClockCycles(dut.clk, 2)

    # Disparo con color 11 (sin motor) -> pasa a EXITO
    await disparar(dut, 0b11, 0)
    await ClockCycles(dut.clk, 3)
    assert get_outputs(dut)["led"] == 0     # EXITO, sensor_salida = 0

    set_inputs(dut, s_out=1, color=0b11)
    await Timer(1, unit="ns")
    assert get_outputs(dut)["led"] == 1     # combinacional
    await ClockCycles(dut.clk, 1)
    set_inputs(dut, s_out=0, color=0b11)
    await Timer(1, unit="ns")
    assert get_outputs(dut)["led"] == 0
    await ClockCycles(dut.clk, 2)

    # Ya en ESPERA: un nuevo disparo con color 00 arranca el motor 1
    await disparar(dut, 0b00, 0)
    await esperar_arranque(dut, 1)


@cocotb.test()
async def test_sensor_entrada_sostenido_no_redispara(dut):
    """Con sensor_entrada fijo en 1 solo cuenta el flanco inicial."""
    await reset(dut)
    set_inputs(dut, s_in=1, color=0b11)               # flanco -> INICIO (sin motor)
    await ClockCycles(dut.clk, 3)                     # ESPERA -> INICIO -> EXITO
    await pulso_salida(dut, color=0b11, s_in=1)       # EXITO -> ESPERA, s_in sigue en 1
    set_inputs(dut, s_in=1, color=0b00)               # sin flanco: no debe disparar
    await ClockCycles(dut.clk, 20)
    o = get_outputs(dut)
    assert o["ocupado1"] == 0 and o["paso1"] == 0


@cocotb.test()
async def test_disparo_con_motor_ocupado_se_pierde(dut):
    """Documenta una limitación: inicio dura 1 ciclo y el stepper lo ignora si está ocupado."""
    await reset(dut)
    await disparar(dut, 0b00, 0)
    await esperar_arranque(dut, 1)

    await pulso_salida(dut, color=0b00)     # FSM vuelve a ESPERA
    await disparar(dut, 0b00, 1)            # motor 1 sigue ocupado

    flancos, _ = await contar_pasos(dut, 1, [2, 3])
    assert flancos <= PASOS_ESPERADOS       # no se encadena una segunda tanda
    assert get_outputs(dut)["dir1"] == 0    # dir_salida conserva la dirección original
