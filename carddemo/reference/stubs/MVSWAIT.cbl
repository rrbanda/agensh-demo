      *================================================================*
      * STUB for MVSWAIT, written from its assembler source
      * legacy/app/asm/MVSWAIT.asm: takes the address of a fullword
      * (the delay in centiseconds, COBSWAIT.cbl:30), starts an
      * interval timer with that delay, waits, returns with R15 = 0.
      * What it does: prints the delay it received on SYSOUT (a line
      * the original does not write: it is there so that the reference
      * records the value COBSWAIT passes) and returns 0.
      * What it does NOT do: it does not wait; elapsed time is not a
      * recorded output. The `MVI 12(13),X'FF'` of the asm (a flag in
      * the caller's save area) has no counterpart.
      *================================================================*
       IDENTIFICATION DIVISION.
       PROGRAM-ID. MVSWAIT.
       DATA DIVISION.
       LINKAGE SECTION.
       01  DELAY-CS                PIC S9(9) BINARY.
       PROCEDURE DIVISION USING DELAY-CS.
           DISPLAY 'MVSWAIT (stub): WAIT OF ' DELAY-CS
                   ' CENTISECONDS, NOT PERFORMED'
           MOVE 0 TO RETURN-CODE
           GOBACK.
