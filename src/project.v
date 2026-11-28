/*
 * Copyright (c) 2024 Your Name
 * SPDX-License-Identifier: Apache-2.0
 */

`default_nettype none

module tt_um_aveliz_vendingmachine (
    input  wire [7:0] ui_in,    // Entradas dedicadas
    output wire [7:0] uo_out,   // Salidas dedicadas
    input  wire [7:0] uio_in,   // IOs: entrada
    output wire [7:0] uio_out,  // IOs: salida
    output wire [7:0] uio_oe,   // IOs: habilitación (1 = salida)
    input  wire       ena,      // siempre 1 cuando el diseño está activo
    input  wire       clk,
    input  wire       rst_n     // reset activo en bajo
);

    // ---------------- Mapa de pines ----------------
    // ui_in[0] = sensor_entrada
    // ui_in[1] = sensor_salida
    // ui_in[2] = dir_entrada
    // ui_in[4:3] = color
    //
    // uo_out[0] = paso_pin1    uo_out[3] = dir_pin1
    // uo_out[1] = paso_pin2    uo_out[4] = dir_pin2
    // uo_out[2] = paso_pin3    uo_out[5] = dir_pin3
    // uo_out[6] = led          uo_out[7] = ocupado1
    // uio_out[0] = ocupado2    uio_out[1] = ocupado3

    wire        sensor_entrada = ui_in[0];
    wire        sensor_salida  = ui_in[1];
    wire        dir_entrada    = ui_in[2];
    wire [1:0]  color          = ui_in[4:3];
    
    wire led, ocupado1, ocupado2, ocupado3;
    wire paso_pin1, paso_pin2, paso_pin3;
    wire dir_pin1,  dir_pin2,  dir_pin3;

    assign uo_out  = {ocupado1, led, dir_pin3, dir_pin2, dir_pin1,
                      paso_pin3, paso_pin2, paso_pin1};
    assign uio_out = {6'b0, ocupado3, ocupado2};
    assign uio_oe  = 8'b0000_0011;

    wire _unused = &{ena, uio_in, ui_in[7:5], 1'b0};

    localparam PASOS_POR_VUELTA       = 200;
    localparam [15:0] PASOS_2_VUELTAS = 2 * PASOS_POR_VUELTA;
    localparam [31:0] VELOCIDAD       = 32'd5;

    wire inicio1, inicio2, inicio3;

    control u_control (
        .clk            (clk),
        .rst            (rst_n),
        .sensor_entrada (sensor_entrada),
        .sensor_salida  (sensor_salida),
	.color          (color),
        .inicio1        (inicio1),
        .inicio2        (inicio2),
        .inicio3        (inicio3),
        .led            (led)
    );

    stepper u_motor1 (
        .clk(clk), .rst(rst_n), .inicio(inicio1), .dir_entrada(dir_entrada),
        .pasos(PASOS_2_VUELTAS), .velocidad(VELOCIDAD),
        .pasos_motor(paso_pin1), .dir_salida(dir_pin1), .ocupado(ocupado1)

    );

    stepper u_motor2 (
        .clk(clk), .rst(rst_n), .inicio(inicio2), .dir_entrada(dir_entrada),
        .pasos(PASOS_2_VUELTAS), .velocidad(VELOCIDAD),
        .pasos_motor(paso_pin2), .dir_salida(dir_pin2), .ocupado(ocupado2)
    );

    stepper u_motor3 (
        .clk(clk), .rst(rst_n), .inicio(inicio3), .dir_entrada(dir_entrada),
        .pasos(PASOS_2_VUELTAS), .velocidad(VELOCIDAD),
        .pasos_motor(paso_pin3), .dir_salida(dir_pin3), .ocupado(ocupado3)
    );

endmodule
