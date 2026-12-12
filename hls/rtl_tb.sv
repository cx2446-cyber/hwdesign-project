// Independent AXI-Lite and AXI stream drivers for the Vitis 2026.1 wrapper.
`timescale 1ns/1ps
module rtl_tb;
reg clk=0, rst=0;
always #5 clk=~clk;
reg [8:0] addr;
reg [31:0] val;
reg aw=0,wv=0;
wire ar,wr,bv;
reg [127:0] din;
reg vin=0,lin=0,rx=0,rs=0;
wire rin,vx,vs,lx,ls;
wire [127:0] dx;
wire [31:0] ds;
wire [15:0] kx,sx;
wire [3:0] ks,ss;
beam dut(.ap_clk(clk),.ap_rst_n(rst),
.s_axi_control_AWVALID(aw),.s_axi_control_AWREADY(ar),.s_axi_control_AWADDR(addr),
.s_axi_control_WVALID(wv),.s_axi_control_WREADY(wr),.s_axi_control_WSTRB(4'hf),
.s_axi_control_WDATA(val),.s_axi_control_BVALID(bv),.s_axi_control_BREADY(1'b1),
.s_axi_control_ARVALID(1'b0),.s_axi_control_ARADDR(9'd0),.s_axi_control_RREADY(1'b1),
.s_axis_TDATA(din),.s_axis_TVALID(vin),.s_axis_TREADY(rin),.s_axis_TLAST(lin),
.s_axis_TKEEP(16'hffff),.s_axis_TSTRB(16'hffff),
.x_axis_TDATA(dx),.x_axis_TVALID(vx),.x_axis_TREADY(rx),.x_axis_TLAST(lx),
.x_axis_TKEEP(kx),.x_axis_TSTRB(sx),
.stat_axis_TDATA(ds),.stat_axis_TVALID(vs),.stat_axis_TREADY(rs),.stat_axis_TLAST(ls),
.stat_axis_TKEEP(ks),.stat_axis_TSTRB(ss));
task write_reg(input [8:0] a,input [31:0] d);
begin
    @(negedge clk); addr=a; val=d; aw=1;
    do @(posedge clk); while (!ar);
    @(negedge clk); aw=0; wv=1;
    do @(posedge clk); while (!wr);
    @(negedge clk); wv=0;
    do @(posedge clk); while (!bv);
end
endtask
integer cyc=0, start_at, prev=-1, ix, ox, os, first_i,last_i,first_x,last_x,last_s,t64,t960;
integer used[0:4],peak[0:4];
integer j,k,job,stall,delay_x,delay_s,fd,rc;
reg [31:0] cfg[0:96],rng;
reg [127:0] src[0:1023],gold[0:8191];
reg [31:0] stat[0:47];
reg [160:0] held_x;
reg [40:0] held_s;
reg took=0;
reg hx=0,hs=0,active=0;
reg [255:0] label_text;
integer l,n,bad,clip;
always @(posedge clk) begin
    cyc=cyc+1;
    if (cyc>700000) $fatal(1,"global timeout");
    if (active) begin
        if (dut.ap_start && start_at<0) start_at=cyc;
        if (hx && (!vx || {dx,kx,sx,lx}!==held_x)) $fatal(1,"x changed");
        if (hs && (!vs || {ds,ks,ss,ls}!==held_s)) $fatal(1,"stat changed");
        hx=vx && !rx; hs=vs && !rs;
        held_x={dx,kx,sx,lx}; held_s={ds,ks,ss,ls};
        took=vin && rin;
        if (took) begin
            if (ix==0) first_i=cyc;
            last_i=cyc; ix=ix+1;
        end
        if (vx && rx) begin
            if (ox>=8192 || dx!==gold[ox] || lx!==(ox==8191) || {kx,sx}!==32'hffffffff)
                $fatal(1,"sample mismatch beat=%d got=%h ref=%h",ox,dx,gold[ox]);
            if (ox==0) first_x=cyc;
            if (ox==512) t64=cyc;
            if (ox==7680) t960=cyc;
            last_x=cyc; ox=ox+1;
        end
        if (vs && rs) begin
            if (os>=48 || ds!==stat[os] || ls!==(os==47) || {ks,ss}!==8'hff)
                $fatal(1,"statistics mismatch beat=%d",os);
            last_s=cyc; os=os+1;
        end
        `include "occupancy.svh"
        for (k=0;k<5;k=k+1) if (used[k]>peak[k]) peak[k]=used[k];
        if (start_at>=0 && cyc-start_at>100000)
            $fatal(1,"timeout %d %d %d fifo=%p",ix,ox,os,used);
        if (dut.ap_done && start_at>=0) begin
            if (ix!=1024 || ox!=8192 || os!=48) $fatal(1,"early done %d %d %d",ix,ox,os);
            $display("JOB %0d stall=%0d start=%0d first_i=%0d last_i=%0d first_x=%0d last_x=%0d last_stat=%0d done=%0d latency=%0d steady=%0d/896",job,stall,start_at,first_i,last_i,first_x,last_x,last_s,cyc,cyc-start_at,t960-t64);
            $display("PEAK %0d %0d %0d %0d %0d",peak[0],peak[1],peak[2],peak[3],peak[4]);
            active=0;
        end
    end
end
initial begin
    fd=$fopen("../cases.txt","r");
    rc=$fscanf(fd,"%s %h %h %h %h",label_text,l,n,bad,clip);
    if (rc!=5 || n!=1024 || l!=4) $fatal(1,"bad fixture");
    for(j=0;j<97;j=j+1) rc=$fscanf(fd,"%h",cfg[j]);
    for(j=0;j<1024;j=j+1)
        for(k=0;k<4;k=k+1) rc=$fscanf(fd,"%h",src[j][32*k+:32]);
    for(j=0;j<8192;j=j+1)
        for(k=0;k<4;k=k+1) rc=$fscanf(fd,"%h",gold[j][32*k+:32]);
    for(j=0;j<48;j=j+1) rc=$fscanf(fd,"%h",stat[j]);
    repeat(8) @(negedge clk); rst=1;
    repeat(8) @(negedge clk);
    write_reg(16,l); write_reg(24,n);
    for(j=0;j<64;j=j+1) write_reg(256+4*j,cfg[j]);
    for(j=0;j<17;j=j+1) write_reg(128+4*j,cfg[64+j]);
    for(j=0;j<16;j=j+1) write_reg(64+4*j,cfg[81+j]);
    rng=6465;
    for(job=0;job<6;job=job+1) begin
        @(negedge clk);
        ix=0; ox=0; os=0; start_at=-1;
        stall=(job<2)?0:(job==2)?1:(job==3)?7:(job==4)?64:-1;
        delay_x=0; delay_s=0;
        for(j=0;j<5;j=j+1) begin used[j]=0; peak[j]=0; end
        active=1; rx=1; rs=1; vin=0; din=src[0]; lin=0;
        write_reg(0,1);
        while(active) begin
            @(negedge clk);
            rng={rng[30:0],rng[31]^rng[21]^rng[1]^rng[0]};
            if (ix==1024) vin=0;
            else if (!vin || took) begin
                vin=(stall==0 || rng[1:0]!=0); din=src[ix]; lin=(ix==1023);
            end
            rx=stall>=0 || rng[4:3]!=0;
            rs=stall>=0 || rng[7:6]!=0;
            if (stall>0 && ox==8191 && delay_x<stall) begin
                rx=0; if(vx) delay_x=delay_x+1;
            end
            if (stall>0 && os==47 && delay_s<stall) begin
                rs=0; if(vs) delay_s=delay_s+1;
            end
        end
        if(stall>0 && (delay_x!=stall || delay_s!=stall)) $fatal(1,"missing stall");
    end
    $display("PASS six maximum blocks");
    $finish;
end
endmodule
