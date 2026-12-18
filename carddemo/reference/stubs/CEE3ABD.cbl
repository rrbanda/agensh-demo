      *================================================================*
      * STUB for CEE3ABD (Language Environment: terminate enclave with
      * an abend). Not in the legacy tree: it is a z/OS LE service.
      * Source: IBM z/OS Language Environment Programming Reference,
      * "CEE3ABD - Terminate enclave with an abend": two fullword
      * integers, the abend code and the timing (0 = abend now, without
      * clean-up; 1 = after clean-up).
      * What it does: prints the abend code and the timing on SYSOUT
      * and ends the run with exit status 99, the status every case
      * that reaches an abend expects (decision in decision-log.md).
      * What it does NOT do: no dump, no abend code in the job log, no
      * condition handling. The runtime closes the files on STOP RUN;
      * on z/OS an abend with timing 0 does not close them, so the last
      * buffered records of a sequential output may be missing there.
      *================================================================*
       IDENTIFICATION DIVISION.
       PROGRAM-ID. CEE3ABD.
       DATA DIVISION.
       LINKAGE SECTION.
       01  ABCODE                  PIC S9(9) BINARY.
       01  TIMING                  PIC S9(9) BINARY.
       PROCEDURE DIVISION USING ABCODE TIMING.
           DISPLAY 'CEE3ABD (stub): ABEND CODE ' ABCODE
                   ' TIMING ' TIMING
           MOVE 99 TO RETURN-CODE
           STOP RUN.
