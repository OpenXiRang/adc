"""adc behavior testbench: verifies channel conversion, tempSensor channel 7, AWD threshold IRQ, and ICR clear."""
import json
import pathlib
import sys

out = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else ".").resolve()
out.mkdir(parents=True, exist_ok=True)
cfg = json.loads(sys.argv[2]) if len(sys.argv) > 2 else {}
label = cfg.get("label", "")
k = cfg.get("knobs") or {}
channels = int(k.get("channels", 4))
temp = bool(k.get("tempSensor", True))

txt = f'''package Adc{label}Tb;

import Vector::*;
import ConfigReg::*;
import RegIf::*;
import Adc::*;

(* synthesize *)
module mkAdc{label}Tb(Empty);
  AdcIfc#(8, 32, {channels}) dut <- mkAdc(AdcCfg {{ tempSensor: {str(temp).title()} }});
  Reg#(Bit#(12)) cyc <- mkConfigReg(0);
  Reg#(Bool) bad <- mkReg(False);

  rule tick;
    cyc <= cyc + 1;
    if (cyc > 1000) begin $display("TIMEOUT"); $finish(1); end
  endrule

  rule drive_ain;
    Vector#({channels}, Bit#(12)) vv = replicate(12'd512);
    vv[1] = 12'd2500;
    dut.pins.chIn(pack(vv));
  endrule

  rule step (cyc >= 2 && cyc[0] == 0);
    Bool failNow = False;
    case (cyc >> 1)
      1: begin
        let x <- dut.regs.access(RegReq {{ addr: 8'hF4, write: False, wdata: 0, wstrb: 4'hF }});
        if (x.rdata != 32'h0600_005B) begin $display("FAIL arch_id=%08h", x.rdata); failNow = True; end
      end
      2: begin
        let _ <- dut.regs.access(RegReq {{ addr: 8'h14, write: True, wdata: 32'd2000, wstrb: 4'hF }}); // AWD_HI=2000
      end
      3: begin
        let _ <- dut.regs.access(RegReq {{ addr: 8'h1C, write: True, wdata: 32'h3, wstrb: 4'hF }}); // EOCIE | AWDIE
      end
      4: begin
        let _ <- dut.regs.access(RegReq {{ addr: 8'h04, write: True, wdata: 32'd1, wstrb: 4'hF }}); // ch1 (2500 > 2000)
      end
      5: begin
        let _ <- dut.regs.access(RegReq {{ addr: 8'h00, write: True, wdata: 32'h3, wstrb: 4'hF }}); // ADON + SWSTART
      end
      9: begin
        let d <- dut.regs.access(RegReq {{ addr: 8'h0C, write: False, wdata: 0, wstrb: 4'hF }});
        if (d.rdata != 2500 || !dut.irq) begin $display("FAIL DR=%0d irq=%0d", d.rdata, dut.irq); failNow = True; end
      end
      10: begin
        let s <- dut.regs.access(RegReq {{ addr: 8'h18, write: False, wdata: 0, wstrb: 4'hF }});
        if (s.rdata != 32'h3) begin $display("FAIL AWD ISR=%08h", s.rdata); failNow = True; end
      end
      11: begin
        let _ <- dut.regs.access(RegReq {{ addr: 8'h20, write: True, wdata: 32'h3, wstrb: 4'hF }}); // ICR
      end
      13: begin
        if (dut.irq) begin $display("FAIL ICR"); failNow = True; end
        if ({str(temp).title()}) begin
          let _ <- dut.regs.access(RegReq {{ addr: 8'h04, write: True, wdata: 32'd7, wstrb: 4'hF }});
        end
      end
      14: begin
        if ({str(temp).title()}) begin
          let _ <- dut.regs.access(RegReq {{ addr: 8'h00, write: True, wdata: 32'h3, wstrb: 4'hF }});
        end
      end
      18: begin
        if ({str(temp).title()}) begin
          let t <- dut.regs.access(RegReq {{ addr: 8'h0C, write: False, wdata: 0, wstrb: 4'hF }});
          if (t.rdata != 2980) begin $display("FAIL tempSensor=%0d", t.rdata); failNow = True; end
        end
        if (bad || failNow) $finish(1);
        $display("PASS adc");
        $finish(0);
      end
    endcase
    if (failNow) bad <= True;
  endrule
endmodule
endpackage
'''
(out / f"Adc{label}Tb.bsv").write_text(txt, encoding="utf-8")
