#!/bin/sh
cd "$1"; i=0; mk(){ i=$((i+1)); printf "$1" > $(printf 'c%02d.csv' $i); }
mk 'a,b\n1,2\n'; mk 'a,b\n1,2'; mk 'a,b\r\n1,2\r\n'; mk '"a,b",c\n"x""y",2\n'; mk '"My, "name" z",3\n'; mk 'a,b\n\n'; mk 'a,b,c\n1\n'; mk 'a\n1,2,3\n'
mk ' a , b \n 1 , 2.5x\n'; mk 'a,,b\n,,\n'; mk '1e3,-4.5,.5,+2,0x10,1.2.3,abc,12abc, 7\n'; mk '"12",34\n'; mk '"a\nb",c\n1,2\n'; mk '"abc\n'; mk 'a,"b"c,d\n'; mk '\n'; mk ''; mk 'a"b,c\n'; mk '"a"\r\n"b"\r\n'; mk '"a"\rb,c\n'; mk 'inf,nan,-0,1e400,  \n'; mk '""\n"",x\n'; mk '"""",y\n'
mk ';Name,Category,ModelBitmap,Rev.RevTime\r\nabc,2,6,2.8\r\n'; mk 'a,b,c\r\n1,2,3\r\n'; mk 'ab,cd\r\n1,2\r\n'; mk 'a\r\n1\r\n'; mk 'a,b\r\n'; mk 'a,b\rc\n'; mk 'a,"b"\r\n1,2\r\n'; mk 'x\ry,b\n'
mk 'a,b\n1,2\n3,4\n'; mk 'a,b\n1,2\n\n'; mk ',\n'; mk 'a,b,\n1,2,\n'; mk '"a" ,b\n'; mk ' "a",b\n'; mk '"a""b""",c\n'; mk '"a"",b\n'; mk 'a,b\n"1",2\n'; mk '1 2,3\n'; mk '-,.,e,1e,--1\n'; mk '1,234,"1,234"\n'
