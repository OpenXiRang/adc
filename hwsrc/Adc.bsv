package Adc;

import Vector::*;
import ConfigReg::*;
import RegIf::*;
import AdcRegs::*;

typedef struct {
  Bool tempSensor;
} AdcCfg;

interface AdcPins#(numeric type channels);
  (* always_ready, always_enabled, prefix = "" *)
  method Action chIn((* port = "ain" *) Bit#(TMul#(channels, 12)) v);
endinterface

interface AdcIfc#(numeric type aw, numeric type dw, numeric type channels);
  interface RegIf#(aw, dw) regs;
  interface AdcPins#(channels) pins;
  (* always_ready *) method Bool irq;
endinterface

module mkAdc#(AdcCfg cfg)(AdcIfc#(aw, dw, channels))
    provisos (Mul#(TDiv#(dw, 8), 8, dw), Add#(_a, 8, aw),
              Add#(_w0, 1, dw), Add#(_w1, 2, dw), Add#(_w2, 4, dw),
              Add#(_w3, 8, dw), Add#(_w4, 12, dw), Add#(_w5, 32, dw),
              Add#(_idx, TLog#(channels), 32));

  AdcRegsIfc#(aw, dw) r <- mkAdcRegs(AdcRegsCfg { tempSensor: cfg.tempSensor });

  Integer nCh = valueOf(channels);

  Wire#(Bit#(TMul#(channels, 12))) ainW <- mkDWire(0);
  Reg#(Bit#(12)) drR       <- mkConfigReg(0);
  Reg#(Bit#(4))  cntR      <- mkConfigReg(0);
  Reg#(Bool)     busyR     <- mkConfigReg(False);
  Reg#(Bit#(2))  isrR[2]   <- mkCReg(2, 0);
  Reg#(Bool)     startP[2] <- mkCReg(2, False);

  Bit#(32) ch32 = zeroExtend(r.chsel);
  Bit#(12) chSample = 0;
  for (Integer i = 0; i < nCh; i = i + 1) begin
    if (ch32 == fromInteger(i)) chSample = ainW[(i * 12 + 11) : (i * 12)];
  end
  Bit#(12) sampleVal = (cfg.tempSensor && r.chsel == 8'd7) ? 12'd2980 : chSample;

  (* no_implicit_conditions, fire_when_enabled *)
  rule drive_regs;
    Bit#(16) nc16 = fromInteger(nCh);
    r.arch_id_in(32'h0600_005B);
    r.cap_in({ 15'b0, pack(cfg.tempSensor), nc16 });
    r.version_in(32'h0001_0000);
    r.dr_in(zeroExtend(drR));
    r.isr_in(zeroExtend(isrR[0]));
    r.temp_cal_in(cfg.tempSensor ? 32'd2980 : 0);
  endrule

  rule step_adc;
    Bit#(2) setIrq = 0;
    if (r.cr_en == 1'b0) begin
      busyR <= False;
      cntR  <= 0;
    end else if (busyR) begin
      if (cntR + 1 >= ((r.smpr == 0) ? 4'd1 : r.smpr)) begin
        drR   <= sampleVal;
        cntR  <= 0;
        busyR <= (r.cr_cont == 1'b1);
        setIrq = 2'b01;
        if (sampleVal < r.awd_lo || sampleVal > r.awd_hi) setIrq = 2'b11;
      end else begin
        cntR <= cntR + 1;
      end
    end else if ((startP[0] && r.cr_start == 1'b1) || r.cr_cont == 1'b1) begin
      startP[0] <= False;
      busyR     <= True;
      cntR      <= 0;
    end
    if (setIrq != 0) isrR[0] <= isrR[0] | setIrq;
  endrule

  rule catch_sw;
    if (r.icr_wr) isrR[1] <= isrR[1] & ~r.icr_wr_val;
    if (r.cr_start_wr) startP[1] <= True;
  endrule

  interface regs = r.regs;
  interface AdcPins pins;
    method Action chIn(Bit#(TMul#(channels, 12)) v); ainW <= v; endmethod
  endinterface
  method Bool irq = ((isrR[0] & r.ier) != 0);
endmodule

endpackage
