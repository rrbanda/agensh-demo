      *================================================================*
      * STUB for COBDATFT, written from its assembler source
      * legacy/app/asm/COBDATFT.asm (record: legacy/app/maclib/
      * COCDATFT.mac = legacy/app/cpy/CODATECN.cpy, 80 bytes).
      * What it does, as the assembler does:
      *  - input type '2' (YYYY-MM-DD): error if output type is '1';
      *    else output = YYYY MM DD without separators (asm VALIDIN2);
      *  - input type '1' (YYYYMMDD): error if output type is '2';
      *    else output = YYYY-MM-DD (asm VALIDIN1);
      *  - other input types: error;
      *  - the bytes of the output date not moved by the asm are left
      *    as they were; return code 0 (SR R15,R15).
      * What it does NOT reproduce:
      *  - asm VALIDIN1 `CLC COINPDT+4,=C'-'` has no explicit length,
      *    so it compares 20 bytes (length attribute of COINPDT) with
      *    the literal pool; taken here as never equal. No caller in
      *    the tree uses input type '1' (CBACT01C uses '2', line 225).
      *  - on error the asm moves 38 bytes from the 13-byte literal
      *    'INVALID INPUT' (`MVC COERMSG,=C'INVALID INPUT'`): the other
      *    25 bytes come from the literal pool and cannot be known
      *    here; the stub moves the 13 bytes and leaves the rest.
      *================================================================*
       IDENTIFICATION DIVISION.
       PROGRAM-ID. COBDATFT.
       DATA DIVISION.
       LINKAGE SECTION.
       01  COREC.
           05  COINTYPE            PIC X.
           05  COINPDT             PIC X(20).
           05  COOUTYPE            PIC X.
           05  COOUTDT             PIC X(20).
           05  COERMSG             PIC X(38).
       PROCEDURE DIVISION USING COREC.
           EVALUATE COINTYPE
             WHEN '1'
               IF COOUTYPE = '2'
                  MOVE 'INVALID INPUT' TO COERMSG(1:13)
               ELSE
                  MOVE COINPDT(1:4) TO COOUTDT(1:4)
                  MOVE '-'          TO COOUTDT(5:1)
                  MOVE COINPDT(5:2) TO COOUTDT(6:2)
                  MOVE '-'          TO COOUTDT(8:1)
                  MOVE COINPDT(7:2) TO COOUTDT(9:2)
               END-IF
             WHEN '2'
               IF COOUTYPE = '1'
                  MOVE 'INVALID INPUT' TO COERMSG(1:13)
               ELSE
                  MOVE COINPDT(1:4) TO COOUTDT(1:4)
                  MOVE COINPDT(6:2) TO COOUTDT(5:2)
                  MOVE COINPDT(9:2) TO COOUTDT(7:2)
               END-IF
             WHEN OTHER
               MOVE 'INVALID INPUT' TO COERMSG(1:13)
           END-EVALUATE
           MOVE 0 TO RETURN-CODE
           GOBACK.
