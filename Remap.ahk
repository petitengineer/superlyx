#NoEnv  ; Recommended for performance and compatibility with future AutoHotkey releases.
; #Warn  ; Enable warnings to assist with detecting common errors.

;;;;;;;;;;;;;;;;;;;;;;;VARIABLES INITIALIZATION
	global TRIGGER_FOR_HOTKEYS := " "
	global equationState := 0
	global boolHotstringActive := 0
	global capslockState := 0
	global capslockStateComplement := 0
	global indicatorAlreadyExists := 0
	global recordedInput := ""
	global Testbool := 1
	global previousMatrixSize := 0
	global moveCommands := Array()
	global PenCounter := 0

SendMode Input  ; Recommended for new scripts due to its superior speed and reliability.
SetWorkingDir %A_ScriptDir%  ; Ensures a consistent starting directory.
#Persistent ;Turns off the box on the botom right for LyX
	SetTimer, TurnOff, 1000
return
;Other script files included
#Include %A_ScriptDir%\Parts\Greek Letters.ahk

;;;;TODO:
;;;;1)Read up an article on a university website and watch a youtube video on regular expressions
;;;;2) Make a genaral function which inserts an array of commands, each command inserts a
;;;;String and each command has the option for an arrow key sequence, space, tab, enter
;;;; and each command has the option for an "expected sequence of actions" which is trigered
;;;; by tab and which moves the cursor to the desirable locationa
;;;3) ***Make program know if you are in an equation or not based off of what is in the moveCommands array.
;;;4) Fix shift locking problem.
;;;;5) Add support to go through a list of possible values for the same shortcut by pressing tab.

;;;;;;;;;;;;;;;;;;;;;;;HASHTAGS
#Include Clip.ahk	;Adds the clipboard function for editing


;;;;;;;;;;;;;;;;;;;;;;;CODE BEGINS

;Tools
 ;F3::		;GIVES VARIABLE STATES
; 	Msgbox, capslockState := %capslockState% capslockStateComplement := %capslockStateComplement% indicatorAlreadyExists := %indicatorAlreadyExists%
 ;return

;F2::
;	MsgBox, %moveCommands%
;return
;;;;;;;;;;;;;;;;;GLOBAL WINDOWS SHORTCUTS




;#If WinActive("ahk_class Chrome_WidgetWin_1") || WinActive("ahk_class OpusApp")
;{
;	F7::
;		Msgbox,,,Pasting :), 2
;		Clipboard := RegExReplace(Clipboard, "\n(?=[^{}]*})", "")
;		Clip(Clipboard)
;	return
;}


;F12::
;WinGetClass, className, A
;qtclassbool := IsQtClassActive()
;MsgBox, The active window's ahk_class is: %className% and %qtclassbool%
;return

;F12::
;WinGetClass, className, A
;if RegExMatch(className, "Qt\d+QWindowIcon")
;{
;    MsgBox, The active window matches the pattern: %className%
;    ; Your code here
;}
;else
;{
;    MsgBox, The active window does not match the pattern.
;}
;return




!^F3::
	Send, {Shift Up}
return

;#IfWinExists
;#RAlt::AppsKey ; Windows key and right alt for apps key.
;#s:: 
;	IfWinNotExist, Snipping Tool
;	{
;		Run SnippingTool.exe
;	}
;	WinActivate, Snipping Tool
;	Sleep, 400
;	Send, ^n
;	return


#IfWinActive ahk_class Chrome_WidgetWin_1
^Enter::
    Send +{Enter}+{Enter}
    Send Reply as concisely as possible.{Enter}
return
#IfWinActive

#IfWinActive


;;;;;;;;;;;;;;;;;GETTING CLIPBOARD IMAGES INTO LYX (VIA SNIPPING TOOL)
#s::
	If ((WinActive("ahk_class Qt5QWindowIcon")!=0 or WinActive("ahk_class Qt5152QWindowIcon")!=0)) ;LyX
	{	;; Auto insert and save an image. DO NOT MESS AROUND WITH CODE; VERY SENSITIVE
		Sleep, 600
		Send, !x
		Send, command-sequence float-insert figure; char-left;down; paste; paragraph-params-apply \align center; inset-settings; {enter}
		Sleep, 300
		Send, {enter}
		Sleep, 200
		Send, !g!s
		Sleep, 2000
		Send, {backspace}{backspace}{backspace}50
		Sleep, 200
		Send, !x
		Sleep, 200
		Send,!l
		Sleep, 200
		Send, {backspace}{backspace}{backspace}50{enter}{up}{right}
		Sleep, 200
		Send, !ea
		Sleep, 100
		Send, !d{}
		Sleep, 200
		Send,!f{}
		Sleep, 100
		Send, !a{}
		Sleep, 100
		Send, !c
		Sleep, 200
		Send, {Left}
		Sleep, 200
		Send, !x{enter}{Left}
		}
	else if(WinActive("ahk_class Microsoft-Windows-Tablet-SnipperToolbar")!=0 or WinActive("ahk_class Microsoft-Windows-Tablet-SnipperEditor")!=0)
	{ ; Snipping tool
		Send, !{space}n
		WinActivate, ahk_class Qt5QWindowIcon
	}
	Else ; Other.
	{	
		Send, #2
		Sleep, 500
		WinActivate, Snipping Tool
		Send, ^n
	} 
return ;;;;END RETURN #s



;;;;;;;;;;;;;;;;;;;;;;LYX CONSTANT KEYBOARD
;#If ((WinActive("ahk_class Qt5QWindowIcon")!=0 or WinActive("ahk_class Qt5152QWindowIcon")!=0)) 
#If IsQtClassActive()
{
	$*Capslock::
	if capslockState = 0
	{
		gosub EQUATION_MODE_TURN_ON
		capslockState = 1
		moveCommands := Array()
	}
	else 
	{
		gosub EQUATION_MODE_TURN_OFF
		capslockState = 0
	}
	return	; END CAPSLOCK
}


IsQtClassActive() {
    WinGetClass, className, A  ; Get class of active window
    ; Regex: Qt followed by 1-4 digits, then QWindowIcon
    return RegExMatch(className, "^Qt\d{1,4}QWindowIcon$")
}


;;;;;;;;;;;;;;;;;;;;;;;;; LYX COMMANDS ONLY IF EQUATION MODE IS ON
	;#If ((WinActive("ahk_class Qt5QWindowIcon")!=0 or WinActive("ahk_class Qt5152QWindowIcon")!=0) and capslockState = "1" ) 
	#If (IsQtClassActive() and capslockState = "1")
 {	
 	#Hotstring EndChars  ``n`t
	#Hotstring * ? c b0 P1	;	?:="Trigger  sub-hotstrings (If you have hot='th', you'll never trigger hot='thi')" 
							;	c:="Case-sensitive hotstrings." 
							;	z:="If hot='zz' typing zzz doesn't trigger twice."
							;	*:="No ending character for Hotstrings."
		^Space::^Space	;Keeps ^space functionality in LyX.
		$*Space::	;*avoids issues when shift is pressed first (or other keys)
			recordedInput := ""
			Input, SingleKey, V, {F13}
			recordedInput := SingleKey 	
			numberOfCapitals := getNumberOfCapitalLetters(recordedInput)
			gotoString :=  recordedInput numberOfCapitals
			if IsLabel(gotoString)
			{
				Goto %gotoString%
			} else
			{	;Send a space or send a movecommand
				Goto SpaceLabel
			}
		return
		*Space Up::
			SendEvent, {F13}
		return
		SpaceLabel:
				;		Sleep, 10 ; might help with glitch (space bar locking)
				if ((recordedInput = "") and !((moveCommands.Length()>0))) ;inverted line with next if
				{	
					SendEvent, % A_Space
				}
				if ((moveCommands.Length()>0) and !(boolHotstringActive) and (recordedInput = "")) {
					removedValue := moveCommands.Pop()
					;if (!InStr(removedValue, "{space}")) ;(Uncomment if getting weird glitches.)
						sendMoveString(removedValue)
				}
		return
;ORDER SENSITIVE HOTSTRINGS
;p, P

;END OF ORDER SENTSITIVE HOTSTRINGS-
;%		(Facilitate the change of enviroments, and lyx objects)
		%a0:
			HotstringHandler("layout Axiom")
			return
		%ab0:
			HotstringHandler("layout Abstract")
			return
		%au0:
			HotstringHandler("layout Author")
			return
		%att0:
			HotstringHandler("argument-insert 1")
			return
		%c0:
			HotstringHandler("paragraph-params \align center")
			return
		%ct0:
			HotstringHandler("citation-insert")
			return
		%dt0:
		%da0:
			HotstringHandler("layout Date")
			return
		%df0:
		%d0: ;example
			HotstringHandler("layout Definition")
			return
		%b0:
			HotstringHandler("branch-insert")
			return
		%bt0:	;Choose branch super type
			HotstringHandler("inset-settings")
		%ex0: ;example
			HotstringHandler("layout Example")
			return
		%exe0: ;example
			HotstringHandler("layout Exercise")
			return
		%en0:
			HotstringHandler("layout Enumerate")
			return
		%fi0: ; figure
			HotstringHandler("command-sequence float-insert figure; char-left; paragraph-break; char-left; command-sequence paragraph-params \align center;")
			return
		%it0: ;example
			HotstringHandler("layout Itemize")
			return
		%l0:
			HotstringHandler("layout Law")
			return
		%le0:
			HotstringHandler("layout Lemma")
			return
		%n0:
			HotstringHandler("layout Author")
			return
		%pr0:
			HotstringHandler("layout Property")
			return
		%pri0:
			HotstringHandler("layout Principle")
			return
		%proof0:
			HotstringHandler("layout Proof")
			return
		%p0:
			HotstringHandler("layout Proposition")
			return
		%q0:
			HotstringHandler("layout Question*")
			
		%Q1:
			HotstringHandler("layout Question")
			return
		%ta0:
			HotstringHandler("command-sequence float-insert table;enter; char-left;char-delete-backward;down;paragraph-params-apply \align center; tabular-insert;")
			return
		%ti0:
			HotstringHandler("layout Title")
			return
		%s0:
			HotstringHandler("layout Section")
			return
		%S1:
			HotstringHandler("layout Section*")
			return
		%so0:
			HotstringHandler("layout Solution*")
			return
		%So1:
			HotstringHandler("layout Solution")
			return
		%ss0:	
			HotstringHandler("layout Subsection*")
			return
		%Ss1:	
			HotstringHandler("layout Subsection")
			return
		%sss0:	
			HotstringHandler("layout Subsubsection*")
			return
		%Sss1:	
			HotstringHandler("layout Subsubsection")
			return
		%st0:
			HotstringHandler("layout Standard")
			return
		%sbs0: ;side by side
			HotstringHandler("command-sequence float-insert figure; escape; char-delete-backward; paragraph-params-apply \align center; box-insert Frameless; word-backward; inset-modify box Box Frameless position ""t"" hor_pos ""c"" has_inner_box 1 inner_pos ""t"" use_parbox 0 use_makebox 0 width ""45line%"" special ""none"" height ""1in"" height_special ""totalheight""; word-forward; inset-insert space \hfill{}; box-insert Frameless; word-backward; inset-modify box Box Frameless position ""t"" hor_pos ""c"" has_inner_box 1 inner_pos ""t"" use_parbox 0 use_makebox 0 width ""45line%"" special ""none"" height ""1in"" height_special ""totalheight"";")
			return
		%mp0:	;minipage
			HotstringHandler("command-sequence box-insert Boxed; char-backward; inset-modify box Box Framed position ""t"" hor_pos ""c"" has_inner_box 0 inner_pos ""t"" use_parbox 0 use_makebox 0 width ""100col%"" special ""none"" height ""1in"" height_special ""totalheight"" thickness ""0pt"" separation ""3pt"" shadowsize ""4pt"" framecolor ""black"" backgroundcolor ""none""; char-forward;")
			return
		%not0:
			HotstringHandler("note-insert")
			return
		%nt0:
			HotstringHandler("layout Note")
			return
		%rc0: ;example
			HotstringHandler("layout Recall")
			return
		%re0: ;example
			HotstringHandler("layout Enumerate-Resume")
			return
		%rm0:
			HotstringHandler("layout Remark")
			return
		%t0:
			HotstringHandler("layout Theorem")
			return
;a, A	
		a0: ;add
			HotstringHandler("+")
			return
		ab0: ; Angled Brackets for vectors
			HotstringHandler("\left\langle \right\rangle", "{Left}")
			return
		ac0:
			HotstringHandler("\arccos\left(\right)", "{Left}")
			return
		ag0:
			HotstringHandler("\arg\left(\right)", "{Left}")
			return
		an0:
			HotstringHandler("\angle")
			return
		ar0:
			HotstringHandler("\textrm{Å}")
			return
		arg0:
			HotstringHandler("\arg")
			return
		as0:
			HotstringHandler("\arcsin\left(\right)")
			return
		at0:
			HotstringHandler("\arctan\left(\right)","{Left}")
			return
		av0:	;average
			HotstringHandler("\bar{}","{Left}")
			return
;b, B
		b0:
			HotstringHandler("\boldsymbol{}", "{Left}", ["{Right}"])
			return
		ba0: ;same as average (av)
			Goto, av0
			return
		bp0:
			HotstringHandler("\begin{cases}\end{cases}", "{Left}{Left}")
			return
		bsp0: ; big space
			HotstringHandler("\qquad")
			return
		br0:
			HotstringHandler("\left[\right]", "{Left}")
			return
		bt0:
			HotstringHandler("\beta")
			return
;c, C
		c0:		;Complex number vectors
			HotstringHandler("\boldsymbol{\widetilde{}}","{Left 2}")
			return
		ca0:
			HotstringHandler("\calclyxapprox", "{Left}{Left}",["{Right}","{escape}{Right}"])
			return
		cb0: ; Curly Braces {}
			HotstringHandler("\left\{\right\}", "{Left}")
			return
		ci0:
			HotstringHandler("\circ")
			return
		cdin0:
			HotstringHandler("\oint_{}^ {}", "{Left}{Up}", ["{Down}{Down}", "{Right}"])	;Also
			return
		ch0:
			HotstringHandler("\chi")
			return
		Ch1:
			HotstringHandler("\mathcal{X}")
			return
		cl0:
			HotstringHandler("\calclyx", "{Left}{Left}{Left}{Left}")
			return
		Cl1:
			HotstringHandler("\calc", "{Left}")
			return
		CL2:
			HotstringHandler("\calculate", "{Left}")
			return
		cn0:
			HotstringHandler("\cancel", "{Left}")
			return
		Cn1:
			HotstringHandler("\cancelto", "{Left}{Left}")
			return
		Cm1:
			HotstringHandler("\mathbb{C}")
			return
		cc0:	;Order matters for this shortcut
			HotstringHandler("\csc\left(\right)", "{Left}")
			return
		ct0:	;Order matters for this shortcut
			HotstringHandler("\cot\left(\right)", "{Left}")
			return
		cth0:
			HotstringHandler("\coth\left(\right)", "{Left}")
			return
		cu0: ; Curly brackets
			HotstringHandler("\left\{ \right\}", "{Left}")
			return
		cr0:
			HotstringHandler("\Centerright")
			return
		cs0:
			HotstringHandler("\cos\left(\right)", "{Left}")
			return
		csh0:
			HotstringHandler("\cosh\left(\right)", "{Left}")
			return
	 	c.0:
			HotstringHandler("\cdot")
			return 
	
;d, D
		da0:	;Defined as
			HotstringHandler("\coloneqq")
			return
		;dd is taken (by the *d*efined *i*ntegral action
		;di, ddi, dddi, ddddi, are taken
		dA1:
			HotstringHandler("\downarrow")
			return
		dg0:
			HotstringHandler("^{\circ}")
			return
		deg0:
			HotstringHandler("\deg\left(\right)", "{Left}")
			return
		dl0:
			HotstringHandler("\delta")
			return
		Dl1:
			HotstringHandler("\Delta")
			return
		dm0:
			HotstringHandler("\dim\left(\right)", "{Left}")
			return
		dt0:
			HotstringHandler("\det\left|\right|", "{Left}")
			return
;e, E
		eb0:
			HotstringHandler()
			return
		ee0:
			HotstringHandler()
			return
		el0:	;type fancy l
			HotstringHandler("\ell")
			return
		eo0:		;element of
			HotstringHandler("\in")
			return
		ep0:
			HotstringHandler("\varepsilon")
			return
		Ep1:
			HotstringHandler("\epsilon")
			return
		Eq1:
			HotstringHandler()
			return
		eq0:
			HotstringHandler("\equiv")
			return
		et0:
			HotstringHandler("\eta")
			return
		eu0: ; Euclidean Norm
			HotstringHandler("\left\Vert \right\Vert", "{Left}")
			return
		ex0:
			HotstringHandler("\exists")
			return
		exp0:
			HotstringHandler("\exp\left(\right)", "{Left}")
			return
		e0:			
			HotstringHandler()
			return
		E1:
			HotstringHandler()
			return
;f, F
		f0:
			HotstringHandler("\dfrac","{Left}{Up}", ["{Tab}", "{Right}"])
			return
		fa0:
			HotstringHandler("\forall")
			return
		;ff is reserved for iff curerntly. (can be changed by reordering)
		fc0:
			HotstringHandler("\mathcal{F}")
			return
		fe0:
			HotstringHandler("\mathscr{E}")
			return
		F1:
			HotstringHandler("\frac","{Left}{Up}", ["{Tab}", "{Right}"])
			return
		fr0: ;Fourier
			HotstringHandler("\mathscr{F}")
			return
		fs0:
			HotstringHandler("\mathscr{F}")
			return
;g, G
		g0:
			HotstringHandler("\geq")
			return
		gc0:
			HotstringHandler("\gcd\left(\right)", "{Left}")
			return
		gm0:
			HotstringHandler("\gamma")
			return
		Gm1:
			HotstringHandler("\Gamma")
			return
		gv0: ; P(A|B) -> A GiVen B
			HotstringHandler("\left|\right.", "{Left}")
			return
;h, H
		hb0:
			HotstringHandler("\hbar")
			return
		ha0:
			HotstringHandler("\hat", "{Left}")
			return
		hm0: ;ohm
			Goto, Mg1
			return
		hom0:
			HotstringHandler("\hom\left(\right)", "{Left}")
			return
		
;i, I
		;if is reserved
		iff0:
			HotstringHandler("\Leftrightarrow")
			return
		ib0: ;integral boundaries
			HotstringHandler("\left.\right|", "{Left}")
			return
		it0:	;Intersection
			HotstringHandler("\cap")
			return
		im0:
			HotstringHandler("\mathbb{I}")
			return
		inf0:
			HotstringHandler("\inf\left(\right)", "{Left}")
			return
		i0:	;spectial i
			HotstringHandler("\imath")
			return	
		;in, inn, innn, innnn, In are taken
;j, J
		jm0:	;special j
			HotstringHandler("\jmath")
			return
;k, K
		kp0: ;kappa, math letter, weird ass k
			HotstringHandler("\kappa")
			return
		kr0:
			HotstringHandler("\ker\left(\right)", "{Left}")
			return
;l, L
		l0:
			HotstringHandler("\leq")
			return
		la0:
			HotstringHandler("\leftarrow")
			return
		lg0:
			HotstringHandler("\log\left(\right)", "{Left}")
			return
		lG1:
			HotstringHandler("\lG\left(\right)", "{Left}")
			return
		li0:
			HotstringHandler("\Leftarrow")
			return
		lim0:
			HotstringHandler("\underset{\rightarrow}{\lim}", "{Left}{Down}:{Left}")
			return
		limi0:
			HotstringHandler("\underset{\rightarrow}{\liminf}", "{Left}{Down}:{Left}")
			return
		lims0:
			HotstringHandler("\underset{\rightarrow}{\limsup}", "{Left}{Down}:{Left}")
			return
		lm0:
			HotstringHandler("\lambda")
			return
		Lm1:
			HotstringHandler("\Lambda")
			return
		ld0:	;Leibnez derivative
			HotstringHandler("\dfrac{d}{d}","{left}{up}",["{Tab}{Right}","{Escape}"])
			return
		ln0: ;logical not
			HotstringHandler("\ln\left(\right)", "{Left}")
			return
		lgn0: ;logical not
			HotstringHandler("\lnot")
			return
		lo0:
			HotstringHandler("\lor")
			return
		lp0:
			HotstringHandler("\alpha")
			return
		lra0: ;Left right arrow
			HotstringHandler("\leftrightarrow")
			return
		lt0:
			HotstringHandler("\mathcal{L}")
			return
		l|0:
			HotstringHandler("\left|\right.", "{Left}")
			return
;m, M
		ma0:
			HotstringHandler("\mapsto")
			return
		mb0:
			HotstringHandler("\mathbb{}", "{Left}")
			return
		mc0:
			HotstringHandler("\mathcal{}", "{Left}")
			return
		mg0:
			HotstringHandler("\omega")
			return
		Mg1:
			HotstringHandler("\Omega")
			return
		mh: ;Unit of cunductance "mho"
			HotstringHandler("\mho")
			return
		mn0:
			HotstringHandler("\min")
			return
		mo0:
			HotstringHandler("\bmod\left(\right)", "{Left}")
			return
		mp0:
			HotstringHandler("\emptyset")
			return
		mP1:
			HotstringHandler("\mp")
			return
		mt0:
			HotstringHandler()
			return
		ms0:
			HotstringHandler("\mathscr{}", "{Left}")
			return
		mu0:
			HotstringHandler("\mu")
			return
		mra0:
			HotstringHandler("\mapsto")
			return
		mx0:
			HotstringHandler("\max")
			return
;n, N
		ne0:	;not element of
			HotstringHandler("\notin")
			return
		nb0:
			HotstringHandler("\nabla")
			return
		nd0:
			HotstringHandler("\overset{\cdot}{}", "{Left}", ["{Right}"])
			return
		ndd0:
			HotstringHandler("\overset{\cdot\cdot}{}", "{Left}", ["{Right}"])
			return
		n0:	;Newtonian derivative
			HotstringHandler()
			return
		nf0:
			HotstringHandler("\infty")
			return
		;Don't bind ni
		nl0:
			HotstringHandler("\ln")
			return
		;ni is a common char sequence in math. Don't register it.
		nn0:
			HotstringHandler("\cup")
			return
		nm0:
			HotstringHandler("\inf")
			return
		nr0: ;norm
			HotstringHandler("\left\Vert \right\Vert", "{Left}")
		nsr0:	;nth square root
			HotstringHandler()
			return
		nt0:
			HotstringHandler("\not")
			return
		nu0:
			HotstringHandler("\nu")
			return
		Nt1:
			HotstringHandler("\mathbb{N}")
			return
		NT2:	
			Goto, it0
			return
		n=0:
			HotstringHandler("\neq")
			return
;o, O
		o0: ;Open parenthesis
			HotstringHandler("\left(\right)")
			return
		ob0:
			HotstringHandler("\bar{}", "{Left}")
			return
		ol0:
			HotstringHandler("\overline", "{Left}")
			return
		os0:	;related :ou, us, uo
			HotstringHandler("\overset", "{Left}{Up}", ["{Tab}"]) 
			return
		oin0:
			HotstringHandler("\displaystyle\varoint") 
			return
		oiin0:
			HotstringHandler("\displaystyle\varoiint") 
			return
		op0:
			HotstringHandler("\oplus")
			return
		ot0:
			HotstringHandler("\tilde{}", "{Left}") 
			return
		ou0: ;related :os, us, uo
			Goto, uo0
			return
		o+0:
			HotstringHandler("\oplus")
			return
;p, P
		p0:
			HotstringHandler("^{\prime}")
			return
		p1:
			HotstringHandler("\overset{\sim}{}","{Left}")
			return
		pa0:
			HotstringHandler("\partial")
			return
		pd0:
			HotstringHandler("\dfrac{\partial}{\partial}", "{Left}{Up}", ["{Tab}{Right}", "{Escape}"])
			return
		Pd1:
			HotstringHandler("\partial")
			return
		ph0:
			HotstringHandler("\phi")
			return
		Ph1:
			HotstringHandler("\Phi")
			return
		pi0:
			HotstringHandler("\pi")
			return
		Pi1:
			HotstringHandler("\Pi")
			return
		pm0:	;Sends plus or minus
			HotstringHandler("\pm")
			return
		pp0:
			HotstringHandler("\approx")
			return
		Pr1:
			HotstringHandler("\Pr\left(\right)", "{Left}")
			return
		pr0:
			HotstringHandler("\stackrelthree{}{\prod}{}","{Left 2}{Right 1}", ["{Right 1}{Left 1}", "{Right 1}"]) ;Also change sm
			return
		ps0:
			HotstringHandler("\psi")
			return
		Ps1:
			HotstringHandler("\Psi")
			return
		pt0:
			HotstringHandler("\propto")
			return
;q, Q
;r, R
		ra0:
			HotstringHandler("\rightarrow")
			return
		re0:
			HotstringHandler("\Re")
			return
		ri0:
			HotstringHandler("\Rightarrow")
			return
		rh0:
			HotstringHandler("\rho")
			return
		Rl1:
			HotstringHandler("\mathbb{R}")
			return
		rt0: ;oRThoganal
			HotstringHandler("\perp")
			return
		Rt1:
			HotstringHandler("\mathbb{Q}")
			return
		r|0:
			HotstringHandler("\left.\right|", "{Left}")
			return
;s, S
		sb0: ; square brackets []
			HotstringHandler("\left[\right]", "{Left}")
			return
		sB1:
			HotstringHandler("\subset")
			return
		sc0:
			HotstringHandler("\sec\left(\right)", "{Left}")
			return
		sf0:
			HotstringHandler("\mathcal{F}")
			return
		sg0:
			HotstringHandler("\sigma")
			return 
		Sg1:
			HotstringHandler("\Sigma")
			return
		sm0:
			HotstringHandler("\stackrelthree{\sum}{}{}", "{Left 2}{Right}{Up}", ["{Tab}", "{Right}"])	;Also change pr
			return
		sn0:
			HotstringHandler("\sin\left(\right)", "{Left}")
			return
		snh0:
			HotstringHandler("\sinh\left(\right)", "{Left}")
			return
		sl0:
			HotstringHandler("\mathcal{L}")
			return
		st0:
			HotstringHandler("/")
			return
		str0:
			HotstringHandler("\star")
			return
		sum0: ;More or less just used for Google Docs Add-on Auto-LaTeX equations
			HotstringHandler("\ensuremath{\sum_{}^ {}}", "{Left 2}{Up}", ["{Down 2}", "{Right}"]) 
			return
		sr0:
			HotstringHandler("\sqrt{}","{Left}")
			return
		s0:
			HotstringHandler("-")
			return
		ssv0:
			HotstringHandler("\mathsf{v}")
			return
		sp0:
			HotstringHandler("\sup\left\{ \right\}", "{Left}")
			return
;t, T
		ta0:
			HotstringHandler("\tau")
			return
		td0:
			HotstringHandler("~")
			return
		tf0:
			HotstringHandler("\therefore")
			return
		th0:
			HotstringHandler("\theta")
			return
		Th1:
			HotstringHandler("\Theta")
			return
		tg0:
			HotstringHandler("\tagged", "{Left}{Left}")
			return
		tm0:
			HotstringHandler("\times")
			return
		tn0:
			HotstringHandler("\tan\left(\right)", "{Left}")
			return
		tnh0:
			HotstringHandler("\tanh\left(\right)", "{Left}")
			return
		tl0:
			HotstringHandler("~")
			return
		tx0:
			HotstringHandler("\text", "{Left}")
			return
			
;u, U
		u0:
			HotstringHandler("\boldsymbol{\hat{}}", "{Left 2}")
			return
		ua0:
			HotstringHandler("\uparrow")
			return
		uf0:	;Unit fraction
			HotstringHandler("\unitfracthree", "{Left}", ["{Right}", "{Down}", "{Escape}"])
			return
		Uf1:
			HotstringHandler("\unitfrac{}{}", "{Left}{Up}", ["{Tab}", "{Escape}"])
			return
		ul0:
			HotstringHandler("\underline", "{Left}")
			return
		uo0:	;related :os, ou, us
			HotstringHandler("\stackrelthree", "{Left}{Up 2}", ["{Down}", "{Down}", "{Escape}"])
			return
		us0:	;related :os, ou, uo
			HotstringHandler("\underset", "{Left}{Down}",["{Tab}"])
			return
		un0:
			HotstringHandler("\unittwo", "{Left}{Left}")
			return
		Un1:
			HotstringHandler("\unitone", "{Left}")
			return
		ut0:
			HotstringHandler("\text{ }", "{Left}")
			return
		
;v, V
		v0:
			HotstringHandler("\boldsymbol{\vec{}}", "{Left}{Left}",["{Right}{Right}"])
			return
		vc0:
			HotstringHandler("\vec{}", "{Left}")
			return
		vp0:
			HotstringHandler("\varphi")
			return
		vb0: ;Vertical Bar
			HotstringHandler("|")
			return
		v.0:
			HotstringHandler("\vdots")
			return
;w,
		Wh1:
			HotstringHandler("\mathbb{Z}")
			return
		wr0:	;Wronskien
			HotstringHandler("\mathcal{W}")
			return
;x, X
		xo0:
			HotstringHandler("\oplus")
			return
		xp0: ;expectation
			HotstringHandler("\mathbb{E}")
			return
		xi0:
			HotstringHandler("\xi")
			return
		Xi1:
			HotstringHandler("\Xi")
			return
;y, Y
;z, Z
		ze0:
			HotstringHandler("\zeta")
			return
		zt0:
			HotstringHandler("\mathcal{Z}")
			return
;Miscellaneous
		<<0:
			HotstringHandler("\ll")
			return
		>>0:
			HotstringHandler("\gg")
			return
		;;;;;;;;;;;;;;;Non-alphabetical keys
		`;::
			Send, {^}{space}
			moveCurser("",["{Escape}"])
		return ;Remapping semi-colon colon key.

		sc028::
			Send, {_}
			moveCurser("",["{Escape}"])
			return	;Remapping ` single quotation mark and double quotation mark key

		*0:	;Sends lower asterix.
			HotstringHandler("\ast")
			return
		(0:
			HotstringHandler("\left\( \right\)")
			return
		(]0:
			HotstringHandler("\left\( \right\]", "{Left}")
			return
		{0:
			HotstringHandler("\left\{ \right\}", "{Left}")
			return		;ALTGR+` is remapped, sc is for scancode of key
		[0:
			HotstringHandler("\left[\right]", "{Left}")
			return		;ALTGR+^ is remapped, sc is for scancode of key
		[)0:
			HotstringHandler("\left\[ \right\)", "{Left}")
			return
		{.0:
			HotstringHandler("\left\{ \right.", "{Left}")
			return
		[.0:
			HotstringHandler("\left\[ \right.", "{Left}")
			return
		.}0:
			HotstringHandler("\left.\right\}", "{Left}")
			return
		.]0:
			HotstringHandler("\left.\right\]", "{Left}")
			return
		|0:	;Hashtag (#) key
			HotstringHandler("\left|\right|", "{Left}")
			return
		|.0:
			HotstringHandler("\left|\right.", "{Left}")
			return
		.|0:
			HotstringHandler("\left.\right|", "{Left}")
			return
		<>0:
			HotstringHandler("\left\langle \right\rangle", "{Left}")
			return

		$^Enter::
			Send, {control down}{enter}{control up}
			moveCurser("{Tab}", ["{Tab}"])
			return
		$!Space::Send,!p	;Opens the enviroment search pane
		$Ralt::Send, ^z
		
		^<::
			HotstringHandler("\leq")
			return
		^+<:: ;Remapping the smaller than key on the french keyboard.
			HotstringHandler("\geq")
			return
			
		;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;Functions
		F1::
			Send, !p{space}
			return

		+.::Send, !m<
		;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;Keys Remap
		
		!Up::Send,!mwi
		!Down::Send,!mwd
		!Right::Send,!mci
		!Left::Send,!mcd
		;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;NUMBER REMAP
		
		&0:
			HotstringHandler("\land")
			return
		
		;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;HOTSTRINGS (:<<hotstring>><<expression>>)
 		:=0:
			Goto, da0
			return
		+-0:	;Sends plus or minus symbol
			HotstringHandler("\pm")
			return
		-+0:	;Sends plus or minus symbol
			HotstringHandler("\mp")
			return
		...0:
		..0:		;Enters "..." in LaTeX
			HotstringHandler("\ldots")
			return
		d..0:
			HotstringHandler("\ddots")
			return
		v..0:
			HotstringHandler("\vdots")
			return
		c..0:
			HotstringHandler("\cdots")
			return
		//0: ;(//0)
			HotstringHandler("\parallel") 
			return

	;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;REDUNDANT HOTSTRINGS
		; WARNING: Order is very important here, e.g. "iin" will triger "in" if "in" comes firts.
		iiiin0:
			HotstringHandler()
			return
		iiin0:
			HotstringHandler()
			return
		iin0:
			HotstringHandler()
			return
		in0:
			HotstringHandler()
			return
		In1:
			HotstringHandler("\int")
			return
		ddddi0:
			HotstringHandler()
			return
		dddi0:
			HotstringHandler()
			return
		ddi0:
			HotstringHandler()
			return
		di0:
			HotstringHandler()
			return
} ;CLOSE CHECK FOR LYX

#If (WinActive("ahk_class Notepad++")!=0)
{
	$^s::		;This command saves and reruns runs the file being edited.
		Send,	{Control Down}{s}{Control Up}	
		Msgbox,,,Restarting your code! :), 2
		Sleep, 1000
		Reload
		return

	F1::	;Deletes the line of code
		Send,^+{Backspace}
		Send, {Backspace}
	return
}

TurnOff:	
	;If ( WinActive("ahk_class Qt5QWindowIcon"))=0
	If (IsQtClassActive())=0
	{
		if (capslockState = 1) and (capslockStateComplement = 0)
		{
			capslockStateComplement = 1 
			gosub EQUATION_MODE_TURN_OFF
		}
	} else
	{
		if (capslockState = 1) and (indicatorAlreadyExists = 0)
		{
			capslockStateComplement = 0
			gosub EQUATION_MODE_TURN_ON
		}
	}	
return ; END TURN OFF

;;;;;;;;;;;;;;;;;;;;LABELS
EQUATION_MODE_TURN_ON:
	if (indicatorAlreadyExists = 0)
	{
		indicatorAlreadyExists = 1
		SetTimer, PROGRESS_OFF, off
		WinGetPos, xpos, ypos, width, height, A
		xbottomright := xpos + width - 212   ;Previously 212
		ybottomright := ypos +  height - 40  ;Previously 40
		progressString := "B1 W200 H28 ZH0 FS11 WS3020 X" xbottomright  " Y" ybottomright " CT00FF00"
		Progress, %progressString%, EQUATION MODE ON
	}
return

EQUATION_MODE_TURN_OFF:
	WinGetPos, xpos, ypos, width, height, A
	xbottomright := xpos + width - 212   ;Previously 212
	ybottomright := ypos +  height - 40  ;Previously 40
	progressString := "B1 W200 H28 ZH0 FS11 WS3020 X" xbottomright  " Y" ybottomright " CTFF0000"
	Progress, %progressString%, EQUATION MODE OFF
	SetTimer, PROGRESS_OFF, -2000
	indicatorAlreadyExists = 0
return


PROGRESS_OFF:
	Progress, off
return	;END OF PROGRESS_OFF

;;;;;;;;;;;;;;;;;;;FUNCTIONS

;Runs for the hotkeys "di", "ddi", "dddi", "ddddi"
definedIntegral(i := 1) {
	Clip("\displaystyle")
	Send, {Left}
	Sleep, 100
	moveCommands.Push("{Space 2}")
	loop %i%
	{
		if (A_Index != 1) {
			moveCommands.Push("{Space}{Tab}")
		}
		moveCommands.Push("{Tab}")
	}
	loop %i%
	{
		Sleep, 200
		Clip("\int_{}^{}")
		Send, {Left}{Left}
	}
	Send, {Right}{Up}
}
;Runs for the hotekeys "in", "inn", "innn", and "innnn"
undefinedIntegral(i := 1) {
	Clip("\displaystyle")
	Send, {Left}
	value=\
	loop %i%
	{
		value=%value%i
	}
	value=%value%nt
	Sleep, 100
	Clip(value)
	Send, {Right}
}

DeleteHotstring() { ;Deletes the last typed Hotstring
	length := StrLen(recordedInput)
	Send, {BackSpace %length%}
	Sleep, 1 ;helps handle speed problems due to Send speed on some PCs.
}

sendMoveString(str) {
	if (str = "")
		return
	NewStr := RegExReplace(str, "}:", "}")
	if !InStr(NewStr, "{Tab}") {
		Send, %NewStr%
		return
	}
	parts := StrSplit(NewStr, "{Tab}")
	Loop % parts.MaxIndex() {
		if (A_Index > 1)
			sendLyXCommandSequence("cell-forward")
		part := parts[A_Index]
		if (part != "")
			Send, %part%
	}
}

MoveCurser(moveCurser, appendToMoveCommands) {	;Moves the curser in the given sequence, and adds its inverse to move commands

	if (moveCurser != "") {
		sendMoveString(moveCurser)
	}
	if (appendToMoveCommands != ""){

		Goto, Make_Append
	}		
	if ((appendToMoveCommands = "") and (moveCurser != "")) { ;Automatic move curser generated
		Newstr := moveCurser
		NewStr := RegExReplace(NewStr, "i)left", "Righty")  ; Returns "aaaXYZzzz" by means of the $1 backreference.
		NewStr := RegExReplace(NewStr, "i)right", "Left")
		NewStr := RegExReplace(NewStr, "i)Lefty", "Right")
		NewStr := RegExReplace(NewStr, "i)Up", "Downy")
		NewStr := RegExReplace(NewStr, "i)Down", "Up")
		NewStr := RegExReplace(NewStr, "i)Upy", "Down")
		NewStr := RegExReplace(NewStr, "}", "},")
		NewStr := RegExReplace(NewStr, "},:", "}")
		NewStr := SubStr(NewStr, 1, StrLen(NewStr) - 1)
		appendToMoveCommands := StrSplit(NewStr, ",")
		Goto, Make_Append	
	}

	Make_Append:
		i = % appendToMoveCommands.MaxIndex()
		if (i != "")
		loop %i%
		{
			moveCommands.Push(appendToMoveCommands[i+1 - A_Index])
		}
	return
}

HotstringHandler(hotStr:="", moveCurser := "", appendToMoveCommands := "") {
	if (recordedInput != "") {
		boolHotstringActive := 1
		if (hotStr = "") ; Need to implement support for hotkeys... (Add condition here.)
		{
			numberOfCapitals := getNumberOfCapitalLetters(recordedInput)
			labelString:= "Hotstring_" recordedInput numberOfCapitals
			if (isLabel(labelString)) ;Actually important due to case sensitivity issues
			{
				DeleteHotstring()
				Goto, % labelString
			}
			else
				Exit
		}
		else	; There is something in hot str.
		{
			if (inStr(recordedInput, "%")) ; used for communication with lyx interface
				Goto, Hotstring_generalPercent
			else 
				GoTo, Hotstring_GENERAL
		}
		Exit
			
			Hotstring_ddddi0:
			Hotstring_dddi0:
			Hotstring_ddi0:
			Hotstring_di0:
				{
					definedIntegral(StrLen(recordedInput) - 1)
					Goto, Hotstring_Close
				}
			Hotstring_iiiin0:
			Hotstring_iiin0:
			Hotstring_iin0:
			Hotstring_in0:
				{
					
					undefinedIntegral(StrLen(recordedInput) - 1)
					Goto, Hotstring_Close
				}
			Hotstring_n0:
				{
					Send, {^}{space}
					Clip("\prime")
					Send, {space}
					Goto, Hotstring_Close
				}
			Hotstring_nsr0:
				{
					Send, !mr
					Goto, Hotstring_CLOSE
				}
			Hotstring_e0:
				{
					Send, ^m
					hotStr:= "\ensuremath{}"
					moveCurser:= "{Left}" ;Helps avoid certain glitches with equations in LyX
					Clip(hotStr)
					MoveCurser(moveCurser, ["{Right 2}"])
					Goto, Hotstring_CLOSE
				}
			Hotstring_ee0:
				{
					Send, ^m
					MoveCurser(moveCurser, ["{Right}"])
					Goto, Hotstring_CLOSE
				}
			Hotstring_eb0: ;empty equation box, no cursor movement.
				{
					Send, ^m
					moveCurser:= "{Right}" ;Helps avoid certain glitches with equations in LyX
					MoveCurser(moveCurser, [""])
					Goto, Hotstring_CLOSE
				}
			Hotstring_E1:
				{
					Send, !iha 	;Helps avoid certain glitches with equations in LyX
					sendMoveString("{Tab}{Home 2}{Right}")
					MoveCurser(moveCurser, ["{Tab}", "{Space}"])
					Goto, Hotstring_CLOSE
				}
			Hotstring_EQ1:
				{
					Send, !ihd
					MoveCurser(moveCurser, ["{Escape}"])
					Goto, Hotstring_CLOSE
				}
			Hotstring_EQ2:
				{
					Send, !ihg
					sendMoveString("{Tab}")
					MoveCurser(moveCurser, ["{Escape}"])
					Goto, Hotstring_CLOSE
				}
			Hotstring_mt0:
				{
					hotStr:= ""					
					Clip(hotstr)
					Sleep, 100
					arrayCommands := Array()
					Send, !ihx
					Sleep, 100
					Send, !r
					Input, numberRows, V, {Tab}{Enter}
					if (numberRows != "")
						Input, numberColumns, V, {Enter} 
					if ((numberRows != "") and (numberColumns != ""))
						previousMatrixSize := numberColumns * numberRows - 1
					if previousMatrixSize > 0
						loop %previousMatrixSize%
						{
							arrayCommands.Push("{Tab}")
						}
					arrayCommands.Push("{Right}")
					MoveCurser(moveCurser, arrayCommands)
					Goto, Hotstring_CLOSE
				}

			Hotstring_generalPercent:
				{
					DeleteHotstring()
					sendLyXCommandSequence(hotStr)
					Goto, Hotstring_CLOSE
				}
			Hotstring_GENERAL:
				{
					DeleteHotstring()
					Clip(hotStr)
					MoveCurser(moveCurser, appendToMoveCommands)
					Goto, Hotstring_CLOSE
				}
			Hotstring_CLOSE:
				{
					recordedInput := ""
					boolHotstringActive := 0
					Exit
				}
	}
}

getNumberOfCapitalLetters(string)
{
	capitalLetters := ["A", "B", "C", "D", "E", "F", "G", "H", "I", "J", "K", "L", "M", "N", "O", "P", "Q", "R", "S", "T", "U", "V", "W", "X", "Y", "Z"]
	numberOfCapitals := 0
	i = % capitalLetters.MaxIndex()
	StringCaseSense On
	loop %i%
	{
		If InStr(string, capitalLetters[A_Index], true) 
		{
			RegExReplace(string, capitalLetters[A_Index], "", ReplacementCount)
			numberOfCapitals := numberOfCapitals + ReplacementCount
		}
	}
	
	return numberOfCapitals
}

sendLyXCommandSequence(lyxCommand) {
	Send, !x
	Sleep, 150
	Clip(lyxCommand)
	Sleep, 150
	Send, {enter}
}