J.Quant.Anal.Sports2023;19(1):37–42
ResearchArticle
BenjaminP.Jacot*andPaulV.Mochkovitch
| Kelly        | criterion | and       | fractional |           | Kelly | strategy         |                 |     | for |        |
| ------------ | --------- | --------- | ---------- | --------- | ----- | ---------------- | --------------- | --- | --- | ------ |
| non-mutually |           | exclusive |            | bets      |       |                  |                 |     |     |        |
|              |           |           |            | favorable |       | odds are present | (Maclean,Thorp, |     | and | Ziemba |
https://doi.org/10.1515/jqas-2020-0122
ReceivedNovember25,2020;acceptedJanuary3,2023; 2011),itcanalsoresultinhighlyvolatilepathstoprofitabil-
publishedonlineJanuary17,2023
ity,withcommonoccurrencesofdownswingsthatresultin
Abstract:This the loss of more than half of the capital (Benter 1994). To
|     | paper examines | how the | Kelly criterion, | a   |     |     |     |     |     |     |
| --- | -------------- | ------- | ---------------- | --- | --- | --- | --- | --- | --- | --- |
mitigatethisrisk,someresearchershavesuggestedadding
strategyformaximizingtheexpectedlog-growthofcapital
|     |     |     |     | constraints, |     | such as limiting |     | maximum | drawdown | (Bus- |
| --- | --- | --- | --- | ------------ | --- | ---------------- | --- | ------- | -------- | ----- |
throughinformedbetting,canbeappliedtonon-mutually
|           |                      |             |       | seti,Ryu, |     | and Boyd 2016) | or the | time | horizon of | the strat- |
| --------- | -------------------- | ----------- | ----- | --------- | --- | -------------- | ------ | ---- | ---------- | ---------- |
| exclusive | bets. These are bets | where there | is no | one-to-   |     |                |        |      |            |            |
onecorrespondencebetweenthebetsandthepossibleout- egy (Deza,Huang, and Metel 2015), or using a fractional
Kellystrategywhichinvolvesbettingafixedfractionofthe
comesofthegame.Thistypeofsituationiscommoninhorse
racing,wheremultipletypesofbetsareavailableforasingle amount suggested by the Kelly criterion (Maclean,Thorp,
andZiemba2011).
race.Thepaperbeginsbyprovidingatheoreticaloverview
TheKellycriterionisausefultoolformakinginformed
oftheKellybettingstrategyandthendiscusseshowitcan
beextendedtonon-mutuallyexclusivebets.Anewformula- decisions about how to allocate capital when betting on
horseraces,particularlywhenconsideringasingletypeof
tionofthefractionalKellystrategy,whichinvolvesbettinga
fixedfractionoftheamountsuggestedbytheKellycriterion, bet(Benter1994) – mostcommontypesofbetsareshown
|     |     |     |     | in  | Table1. | While there | have been | case | studies examining |     |
| --- | --- | --- | --- | --- | ------- | ----------- | --------- | ---- | ----------------- | --- |
isalsopresentedforthistypeofscenario.
theuseoftheKellycriterionfortheWinbet(Smoczynski
Keywords:constrainedprogramming;Kellycriterion;opti- andTomkins2010)and,lessfrequently,forexoticbetslike
mization;risk;sports. Superfecta(Deza,Huang,andMetel2015),therehasnotyet
beenacomprehensiveapproachtoapplyingtheKellycrite-
riontosituationswheremultipletypesofbetsareavailable
1 Introduction
forasinglerace.Thisisthegapinresearchthatthecurrent
paperaimstoaddress.
1.1 Howmuchshouldagamblerbet?
| When a | gambler has identified | favorable | odds, they | must |                                      |     |     |     |     |     |
| ------ | ---------------------- | --------- | ---------- | ---- | ------------------------------------ | --- | --- | --- | --- | --- |
|        |                        |           |            | 1.2  | IntroducingtheKellycriterion:asimple |     |     |     |     |     |
decidehowmuchtobet.Thecorrectamountwilldependon
case
thegambler’sobjectives.Forexample,agamblermaywant
tomaximizetheexpectedvalueoftheircapitalbybettingall Assumeacoin-tossinggamewhereprobabilitiesforHeads
|     |     |     |     |     |     | p q |     |     |     | p+q= |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | ---- |
ofit,butthisstrategyisriskyinthelongrunandcouldlead and Tails are and respectively. Naturally, 1.
tothegambler’sruiniftheycontinuetoplayindefinitely. Beforeeachnewtoss,theplayerisofferedtobetonHeads.
|     |     |     |     | Thereturnisr+ |     | >   |     |     |     |     |
| --- | --- | --- | --- | ------------- | --- | --- | --- | --- | --- | --- |
The Kelly criterion (Kelly 1956), on the other hand, 0whentheplayerwins.Reversely,itis
aims to maximize the expected log-growth of capital by r− =− 100 % .Thecoinisbiasedtotheplayer’sadvantage,
suchthatp>q.
bettingafixedfractionofavailablecapital,therebyavoiding
| ruin1 |     |     |     |     |     |     |     |     | p, q | r+  |
| ----- | --- | --- | --- | --- | --- | --- | --- | --- | ---- | --- |
While the Kelly criterion has some desirable prop- As the tosses are independent and and are
erties,2 such as almost surely diverging to infinity when constant,thebetamountisaconstantratioaoftheplayer’s
|     |     |     |     | capital(Thorp2006).ForaninitialcapitalC |     |     |     |     | ,thecapitalC |     |
| --- | --- | --- | --- | --------------------------------------- | --- | --- | --- | --- | ------------ | --- |
N
0
afterNtrialsbecomes:
| For more | details, an exhaustive | listing of pros and | cons of the | Kelly |     |     |     |     |     |     |
| -------- | ---------------------- | ------------------- | ----------- | ----- | --- | --- | --- | --- | --- | --- |
criterionisgivenin(Maclean,Ziemba,andBlazenko1992,Table1).
|     |     |     |     |     |     | C (a) =C | (1 +ar+ | ) W (1 | −a) L | (1) |
| --- | --- | --- | --- | --- | --- | -------- | ------- | ------ | ----- | --- |
|     |     |     |     |     |     | N        | 0       |        |       |     |
*Correspondingauthor:BenjaminP.Jacot,IndependentResearcher,
Paris,France,E-mail:bjacot@alum.mit.edu.
|     |     |     |     | whereW |     | andLaretherespectivenumberofexperienced |     |     |     |     |
| --- | --- | --- | --- | ------ | --- | --------------------------------------- | --- | --- | --- | --- |
https://orcid.org/0000-0001-7054-647X
winsandlosses,andW+L=N.Thelog-growthofcapital
| PaulV.Mochkovitch, | IndependentResearcher,Paris,France |     |     |     |     |     |     |     |     |     |
| ------------------ | ---------------------------------- | --- | --- | --- | --- | --- | --- | --- | --- | --- |

—
38 B.P.JacotandP.V.Mochkovitch:Kellystrategiesfornon-mutuallyexclusivebets
Table1:Examplesofbetsforhorseracewagering.
k=
G ∞(a
f
)
(6)
G ∞(a∗)
Type Explanation thenaccordingto(3),k≈ 0.75fora ∕a∗ = 0.5andk≈ 0.55
f
Win Pickthewinninghorse. for a ∕a∗ = 0.33. Therefore, 75% (respectively 55%) of the
f
Place Pickthehorsefinishingfirstorsecond.
maximal expected log-growth is preserved when dividing
Show Pickthehorsefinishingfirst,secondorthird.
theoptimalallocationby2(respectively3).
Exacta Picktoptwofinishersincorrectorder.
Quinella Picktoptwofinishersineitherorder.
Trifecta Picktopthreefinishersincorrectorder.
1.3 ExtensionoftheKellycriterionto
Superfecta Picktopfourfinishersincorrectorder.
mutuallyexclusivebets
overNtrialsG isgivenby: Bets are considered to be mutually exclusive if there is a
N
( ) one-to-one correspondence between bets and all possible
G (a) = 1 log C N = W log(1 +ar+ ) + L log(1 −a) outcomes,asillustratedinFigure1.Inaracewithnhorses,
N N C N N
0
aWinbetdefinesnmutuallyexclusiveoutcomes,eachcor-
(2)
respondingtobettingonasinglehorsetowin.Itisassumed
For infinitely many trials, W → p, L →q and the
N N thatonlyonehorsecanwinandthereisnopossibilityofa
expectedlog-growthofcapitalbecomes:
tie.Theprobabilityforoutcomei,e.g.horseiwinstherace,
∑
G ∞(a) = p log(1 +ar+ ) +q log(1 −a) (3) isdenotedasp i andthus p i = 1.
TheKellycriteriondirectlyextendstosuchbets.Letr+
i
Here,logfunctionscontainthediscountfactorofcapi- andr− =− 100 % bethereturnsforbetiincaseofsuccess
i
talforeachoutcome.Inaddition,theyareeachweightedby orloss,respectively.Then(3)becomes:
theprobabilityofthegivenoutcome.Inwhatfollows,G ∞ ∑ ( ( ))
willbeexpressedinmorecomplexwaysbutthisinterpre- G ∞(a) = p i log b+a i 1 +r i + (7)
tationwillholdtrue.
1≤i≤n
The Kelly criterion consists in maximizing (3) under wherea= (a) isthevectorofbetamountsexpressedas
i 1≤i≤n
constraint: constantratiosoftheplayer’scapitalandbistheconstant
0≤a<
1 (4) ratioofcapitalthatisnotbet:
as neither short betting, nor leverage are usually allowed
b=
1
−1⊺a
(8)
or feasible in most betting platforms. Equation (3) being
concave,themaximumisfoundwhenitsfirstderivativeis
Again,thelogfunctionsin(7)containthediscountfac-
zero-valued.Providing(4)ismet,thecorrespondingratiois:
torofcapitalforeachoutcome,weightedbytheprobability
a∗ = p− q
(5)
of the latter. For a given outcome, only one bet brings a
r+
positivereturnwhereasallothersarelost.Thefinalcapital
The fractional Kelly strategy then consists in betting isthusthesumofthecapitalthatwasnotbetandthegains
onlyafractiona ofa∗ eachtime.Itisgoodpracticetohave fromthewinningbet.
f
a ≤a∗∕ 2 (Benter 1994). It enables to counterbalance the
f
estimationerrorsforpandq,astheyareusuallyunknown.
It also directly reduces the drawdowns of the strategy, as
less capital is bet at each new trial. Finally, the fractional
KellystrategydeterioratesG ∞byalowerfactorthana
f
∕a∗ ,
becauseofitsconcavity.Thisgoestothebettor’sinterest.
Taking the example of small favorable odds such as
p= 51 % , and for r+ =+ 100 % , then (5) brings a∗ = 2 % .3
Defining:
Figure1: Mutuallyexclusivebets:eachbetdeliversapositivereturnfor
3 Thisisaisawell-knownresult(Kelly1956;Kempton2011;Thorp strictlyoneofallpossibleoutcomes.Thereareasmanybetsaspossible
2006). outcomes.

|     |     |     |     |     |     |     |     |     |     |     |     |     | — 39 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | ---- |
B.P.JacotandP.V.Mochkovitch:Kellystrategiesfornon-mutuallyexclusivebets
Maximizing(7)canbeperformedwithLagrangianopti-
| mization.Moreprecisely,closed-formsolutionsfora∗ |     |     |     |     |     |     | can |     |     |     |     |     |     |
| ------------------------------------------------ | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
bederivedfromsolvingKarush–Kuhn–Tuckerconditions
–see(Kempton2011)fordetailedresolution.
|     | However, | the fractional | Kelly | strategy |     | becomes | more |     |     |     |     |     |     |
| --- | -------- | -------------- | ----- | -------- | --- | ------- | ---- | --- | --- | --- | --- | --- | --- |
complex.Foragivenkasdefinedin(6),whatisthefraction
| a   | ofeachoptimalallocationratioa∗ |     |     |     | ?Putdifferently,a |     |     |     |     |     |     |     |     |
| --- | ------------------------------ | --- | --- | --- | ----------------- | --- | --- | --- | --- | --- | --- | --- | --- |
| f,i |                                |     |     |     | i                 |     | f   |     |     |     |     |     |     |
needstosolve:
|     |     | min 1⊺a |     |     |     |     | (9a) |     |     |     |     |     |     |
| --- | --- | ------- | --- | --- | --- | --- | ---- | --- | --- | --- | --- | --- | --- |
a
|     |     | s.t. G | ∞(a) ∕G | ∞(a∗ | )≥k |     |     |     |     |     |     |     |     |
| --- | --- | ------ | ------- | ---- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
(9b)
|     |     | a   | ≥0 , | 1≤i≤n |     |     |     |     |     |     |     |     |     |
| --- | --- | --- | ---- | ----- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
i (9c) Figure2: Non-mutuallyexclusivebets:eachbetdeliversapositivereturn
foroneorseveralofallpossibleoutcomes.Thenumberofoutcomesn
|     | Itisindeeddesirabletobetaslittlecapitalaspossible |     |     |     |     |     |     | andbetsmisdifferent. |     |     |     |     |     |
| --- | ------------------------------------------------- | --- | --- | --- | --- | --- | --- | -------------------- | --- | --- | --- | --- | --- |
whilekeepingtheexpectedlog-growthabovethresholdk.
| Naturally,a |     | mustalsoverify1⊺a |     | ≤1.Theresolutionof(9) |     |     |     |     |     |     |     |     |     |
| ----------- | --- | ----------------- | --- | --------------------- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
|             | f   |                   |     | f                     |     |     |     |     |     |     |     |     |     |
isdescribedinthenextsection,forthebroadercaseofnon- as compared to (11). It is thus a pivotal step in the resolu-
tionofKellycriterionfornon-mutuallyexclusivebets.The
mutuallyexclusivebets.
|     |     |     |     |     |     |     |     | advantage | is indeed that | the | computation | of  | the gradient |
| --- | --- | --- | --- | --- | --- | --- | --- | --------- | -------------- | --- | ----------- | --- | ------------ |
andHessianbecomesstraightforward:
| 2 Generalization |     |     | to  | non-mutually |     |     |     |     |     |     |     |     |     |
| ---------------- | --- | --- | --- | ------------ | --- | --- | --- | --- | --- | --- | --- | --- | --- |
∑
p
|           |     |      |     |     |     |     |     |     | ∇ G = |     | i r  |     | (13) |
| --------- | --- | ---- | --- | --- | --- | --- | --- | --- | ----- | --- | ---- | --- | ---- |
| exclusive |     | bets |     |     |     |     |     |     | a ∞   | +r  | ⊺a i |     |      |
i 1 i
∑ p
|     |                      |     |     |     |     |     |     |     | ∇2 =− |     |        | r⊺    |      |
| --- | -------------------- | --- | --- | --- | --- | --- | --- | --- | ----- | --- | ------ | ----- | ---- |
|     |                      |     |     |     |     |     |     |     | G     | (   | i      | ) r   | (14) |
| 2.1 | Theoreticalframework |     |     |     |     |     |     |     | a ∞   |     | +r ⊺ a | 2 i i |      |
i 1
i
Letnandmdenotethenumberofdifferentoutcomesand
|      |               |           |         |     |       |               |     | and the | Kelly criterion | can be | expressed | as  | the following |
| ---- | ------------- | --------- | ------- | --- | ----- | ------------- | --- | ------- | --------------- | ------ | --------- | --- | ------------- |
| bets | respectively. | Similarly | Figures |     | 1 and | 2 illustrates | the |         |                 |        |           |     |               |
optimizationproblem:
non-mutuallyexclusivebetssituation.Inahorserace,the
n different outcomes correspond to the order in which max G (15a)
∞
a
| the | horses finish | first, | second, | and | third. | All bets | except |     |      |        |         |     |     |
| --- | ------------- | ------ | ------- | --- | ------ | -------- | ------ | --- | ---- | ------ | ------- | --- | --- |
|     |               |        |         |     |        |          |        |     | s.t. | +r⊺ a> | , 1≤i≤n |     |     |
theSuperfectabetfromTable1areoffered,totalingmbets. 1 0 (15b)
i
Thismeansthatm>nandthebetsarenon-mutuallyexclu-
|       |         |          |         |      |          |         |     |     | a   | ≥0 , 1≤ | j≤m |     |       |
| ----- | ------- | -------- | ------- | ---- | -------- | ------- | --- | --- | --- | ------- | --- | --- | ----- |
|       |         |          |         |      |          |         |     |     |     | j       |     |     | (15c) |
| sive, | as more | than one | bet may | have | positive | returns | for |     |     |         |     |     |       |
1⊺a≤1
| eachoutcome. |     |     |     |     |     |     |     |     |     |     |     |     | (15d) |
| ------------ | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | ----- |
i
|     | The vector | of bet | returns | for outcome |     | needs | to be |          |             |           |              |     |          |
| --- | ---------- | ------ | ------- | ----------- | --- | ----- | ----- | -------- | ----------- | --------- | ------------ | --- | -------- |
|     |            |        |         |             |     |       |       | Deriving | closed-form | solutions | analytically |     | for such |
introducedtogeneralizetheKellycriteriontonon-mutually
optimizationproblemistedious,asopposedtothecaseof
exclusivebets:
|     |     |     |     |     |     |     |     | m u tu a l ly | e x clu s i ve b | e t s in | ( K e m pt | o n 20 | 1 1) . K a r u s h – |
| --- | --- | --- | --- | --- | --- | --- | --- | ------------- | ---------------- | -------- | ---------- | ------ | -------------------- |
r = (r
|     |                            |     | i i,j | ) 1≤j≤m             |     |     | (10) |             |                    |            |            |             |                        |
| --- | -------------------------- | --- | ----- | ------------------- | --- | --- | ---- | ----------- | ------------------ | ---------- | ---------- | ----------- | ---------------------- |
|     |                            |     |       |                     |     |     |      | K u h n – T | uck e r c o n diti | o n s a re | v a l id   | s i nce     | t h e o b j e c ti v e |
|     | Here,severalreturnswithinr |     |       | maybepositiveandthe |     |     |      |             |                    |            |            |             |                        |
|     |                            |     |       | i                   |     |     |      | function    | is concave         | and all    | inequality | constraints | are                    |
− % .ForI
othersareequalto 100 i thesetofbetindiceswith linearandregularenough.Solvingthesystemofequations
positivereturnsunderoutcomei,(7)becomes:
resultingfrom(12)to(13)iscomplexduetotheexpressions
|     |        |     | (   |     |      | )   |     |         |                                            |     |     |     |     |
| --- | ------ | --- | --- | --- | ---- | --- | --- | ------- | ------------------------------------------ | --- | --- | --- | --- |
|     |        |     |     |     |      |     |     | ofG and | ∇ G ∞.Therefore,agradient-descentnumerical |     |     |     |     |
|     |        | ∑   |     | ∑   | (    | )   |     | ∞       | a                                          |     |     |     |     |
|     | G ∞(a) | = p |     | b+  | a +r | +   |     |         |                                            |     |     |     |     |
i log k 1 (11) approach is preferred in the examples of the following
k
1≤i≤n k∈I section. This approach is particularly efficient because it
i
usesthegradient,whichisthedirectionofsteepestascent,
whichsimplifies,using(8)and(10),as:
∑ ( ) to iteratively update the solution and find the optimal
|     |     | G ∞(a) = | p   |     | +r⊺ a |     |     |     |     |     |     |     |     |
| --- | --- | -------- | --- | --- | ----- | --- | --- | --- | --- | --- | --- | --- | --- |
i log 1 (12) solution more quickly. In the context of (12) and (13),
i
1≤i≤n
|     |     |     |     |     |     |     |     | knowing | the gradient | allows | the approach |     | to efficiently |
| --- | --- | --- | --- | --- | --- | --- | --- | ------- | ------------ | ------ | ------------ | --- | -------------- |
This equation is a more general expression of (7). update the solution because the gradient points in the
Thanksto(10),G ∞isnowexpressedinamuchsimplerway direction that will result in the greatest increase in the

40 —
B.P.JacotandP.V.Mochkovitch:Kellystrategiesfornon-mutuallyexclusivebets
p
| objectivefunction.Similarly,inthecontextof(9),knowing |     |     |     |     |     |     |     | [   | ]⎡  |       |     | ⎤   |     |
| ----------------------------------------------------- | --- | --- | --- | --- | --- | --- | --- | --- | --- | ----- | --- | --- | --- |
|                                                       |     |     |     |     |     |     |     |     | + − | +a∗ + | +a∗ | +⎥  |     |
|                                                       |     |     |     |     |     |     |     | r   | r ⎢ | 1 r   | r   |     |     |
the gradient of the non-linear constraint in (9b) allows 1 1 ⎢ 1 1 q 2 2 ⎥=0 (19)
r + r −
the approach to efficiently update the solution because it ⎢ +a∗r−+a∗r−⎥
|         |              |          |           |        |             |           |         |     | 2 2 ⎣1    |        |                 | ⎦   |         |
| ------- | ------------ | -------- | --------- | ------ | ----------- | --------- | ------- | --- | --------- | ------ | --------------- | --- | ------- |
|         |              |          |           |        |             |           |         |     |           | 1 1    | 2               | 2   |         |
| can use | the gradient | to       | determine | the    | direction   | that will |         |     |           |        |                 |     |         |
| result  | in the       | greatest | increase  | in the | constraint. | Overall,  |         |     |           |        |                 |     |         |
|         |              |          |           |        |             |           | Because | of  | (17a) and | (17b), | the determinant |     | of such |
having access to the gradient information allows the systemisnecessarilyzero-valued,leadingtor+r− =r+r− .
|     |     |     |     |     |     |     |     |     |     |     |     |     | 1 2 2 1 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | ------- |
gradient-descentnumericalapproachtomorequicklyfind
Therefore:
theoptimalsolution. – A maximum with zero-valued gradient in both
|     |     |     |     |     |     |     | directions |       | exists if       | returns | are proportional |       | between      |
| --- | --- | --- | --- | --- | --- | --- | ---------- | ----- | --------------- | ------- | ---------------- | ----- | ------------ |
|     |     |     |     |     |     |     | both       | bets. | The determinant |         | of (19)          | being | zero-valued, |
2.2 Examples
maximumisnotuniqueandverifies:
|        |                     |              |     |      |           |            |     |     |      |         | (   | )   |      |
| ------ | ------------------- | ------------ | --- | ---- | --------- | ---------- | --- | --- | ---- | ------- | --- | --- | ---- |
| 2.2.1  | Twobets,twooutcomes |              |     |      |           |            |     |     | r−   |         |     |     |      |
|        |                     |              |     |      |           |            |     |     |      |         | p   | q   |      |
|        |                     |              |     |      |           |            |     |     | a∗ + | 2 a∗ =− | +   |     | (20) |
|        |                     |              |     |      |           |            |     |     | r    | −       | r−  | r+  |      |
|        |                     |              |     |      |           |            |     |     | 1    | 2       |     |     |      |
| Taking | the same            | coin-tossing |     | game | as in the | single bet |     |     |      | 1       | 1   | 1   |      |
example, two bets are now proposed. All else equal, the regardlessof(17c)and(17d).
|                            |     |     |     |     |     |     |                |     | r + r +   |                               |     |     |     |
| -------------------------- | --- | --- | --- | --- | --- | --- | -------------- | --- | --------- | ----------------------------- | --- | --- | --- |
|                            |     |     |     |     |     |     | – Reversely,if |     | ≠         | thenonedirectionofthegradient |     |     |     |
| infinitelog-wealthbecomes: |     |     |     |     |     |     |                |     | r− 1 r− 2 |                               |     |     |     |
( ) i s no t z er o- v a l 1 u e d a 2 t t he ma xi m u m of G . Th e so l u t i o n
|     |       | ,a = |         | +a ++a | +   |     |     |     |     |     |     | ∞   |     |
| --- | ----- | ---- | ------- | ------ | --- | --- | --- | --- | --- | --- | --- | --- | --- |
|     | G ∞(a | )    | p log 1 | r      | r   |     |     |     |     |     |     |     |     |
1 2 1 1 2 2 f or (1 5 ) is t h u s f ou n d on a b or d er o f th e a dm i s s i b l e
|     |     |     |     | (       |     | )    |                      |     |     |      |                          |     |     |
| --- | --- | --- | --- | ------- | --- | ---- | -------------------- | --- | --- | ---- | ------------------------ | --- | --- |
|     |     |     | +q  | +a r−+a | r−  |      | domain,whereeithera∗ |     |     | ora∗ |                          |     |     |
|     |     |     | log | 1       |     | (16) |                      |     |     |      | iszero-valued.Putdiffer- |     |     |
|     |     |     |     | 1       | 1 2 | 2    |                      |     |     | 1    | 2                        |     |     |
ently,onlythemostrewardingofthetwobetsiskeptin
underconstraints:
theallocation.Nonumericaloptimizationisneededas
(5)canbeuseddirectly.
|     |     | +a   | r++a | r+ > |     |       |     |     |     |     |     |     |     |
| --- | --- | ---- | ---- | ---- | --- | ----- | --- | --- | --- | --- | --- | --- | --- |
|     |     | 1    | 1    | 2    | 0   | (17a) |     |     |     |     |     |     |     |
|     |     |      | 1    | 2    |     |       |     |     |     |     |     |     |     |
|     |     | 1 +a | r−+a | r− > | 0   | (17b) |     |     |     |     |     |     |     |
1 1 2 2 Cases (b)and(c)in Figure3and Table2 illustrateeach of
,a these two cases, respectively. In addition, case (a) shows
|     |     |     | a   | ≥0  |     | (17c) |     |     |     |     |     |     |     |
| --- | --- | --- | --- | --- | --- | ----- | --- | --- | --- | --- | --- | --- | --- |
1 2
|     |     |     |     |       |     |       | that no | bets are                                   | placed | when no | favorable | odds | exist, i.e. |
| --- | --- | --- | --- | ----- | --- | ----- | ------- | ------------------------------------------ | ------ | ------- | --------- | ---- | ----------- |
|     |     |     | a   | +a ≤1 |     |       |         |                                            |        |         |           |      |             |
|     |     |     |     |       |     | (17d) | p= 50 % | andpositivereturnsareequaltonegativeonesin |        |         |           |      |             |
1 2
absoluteterms.
anditsgradientis:
|      |        |                                       | [      | ]    |       | [ ]    |                                                     |     |     |     |     |     |     |
| ---- | ------ | ------------------------------------- | ------ | ---- | ----- | ------ | --------------------------------------------------- | --- | --- | --- | --- | --- | --- |
|      |        |                                       | r +    |      |       | r −    |                                                     |     |     |     |     |     |     |
| ∇G   | =      | p                                     |        | +    | q     |        | 2.2.2 Twobets,threeoutcomes                         |     |     |     |     |     |     |
|      |        |                                       | 1      |      |       | 1      |                                                     |     |     |     |     |     |     |
|      | ∞ 1 +a | r+ +a                                 | r+ r + | 1 +a | r− +a | r− r − |                                                     |     |     |     |     |     |     |
|      |        | 1                                     | 2      |      | 1     | 2      |                                                     |     |     |     |     |     |     |
|      |        | 1                                     | 2 2    |      | 1     | 2 2    |                                                     |     |     |     |     |     |     |
|      |        |                                       |        |      |       | (18)   | ThisexampleissummarizedinTable3.Here,thetwobets     |     |     |     |     |     |     |
|      | ∇G     | =0isnotalwaysverifiedwhere(16)ismaxi- |        |      |       |        |                                                     |     |     |     |     |     |     |
| Yet, | ∞      |                                       |        |      |       |        | arenon-mutuallyexclusive,asbothbringapositivereturn |     |     |     |     |     |     |
mal.Ifitwere,thenper(18): if outcome 1 occurs. However they are opposed under
|     |     | (a) |     |     |     |     | (b) |     |     |     |     | (c) |     |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
Figure3: ThreeexamplesofG∞fortwobetsandtwooutcomes,asdetailedinTable2.

—
B.P.JacotandP.V.Mochkovitch:Kellystrategiesfornon-mutuallyexclusivebets 41
Table2:Parametersusedincases(a),(b)and(c)inFigure3.
( ) ( )
Case p r
1
+,r
1
− r
2
+,r
2
− a∗ a f(k = 0.75) G ∞(a∗)
(a) 50% (100%,−100%) (100%,−100%) (0%,0%) (0%,0%) 0
(b) 60% (100%,−100%) (100%,−100%) a∗+a∗=20% a +a =10.1% 0.0201
1 2 f, f,
(c) 50% (100%,−80%) (120%,−100%) (12.5%,0%) (6.2%,0%) 0.0062
Table3:Inputandoutputsummary. Oliphant 2020). The gradient of non-linear constraint (9b)
given by (13) is specified for faster convergence of the
Outcome p i r i a∗ a f(k = 0.75) G ∞(a∗) algorithm. The computed a f is also shown in Figure 4. It
i=1 60% (200%,100%) should be noted that the most allocated bet in a∗ and a f
i=2 20% (−100%,−100%) (20%,40%) (16.3%,14.5%) 0.2059 is different, stressing the interest for risk versus reward
i=3 20% (−100%,100%) considerations.
outcome3.Finally,theybothcorrespondtoalossunderout- 3 Conclusions
come2.Overall,thefirstbetbringsahigherreturnthanthe
secondone,butnotasfrequently.Bothbetsseemtherefore
The existing research on wagering for horse racing typi-
ofinterest.
callyfocusesonindividualbettypes,suchasselectingthe
Here,a∗
isfoundbysolving(15)usingthetrustregion
winninghorse(SmoczynskiandTomkins2010)orplacinga
algorithmdevelopedin(Conn,Gould,andToint2000)and
Superfectabet(Deza,Huang,andMetel2015).
implemented in (Virtanen, Gommers, and Oliphant 2020).
However, in order to maximize profits, it is neces-
Thisgradient-descentapproachisofinterestasithandles
sary to consider the full range of available bet types.
efficiently boundary constraints (15c) and (15d) and takes
Some allocation models, such as the Kelly criterion, have
(14)intoaccountformoreefficientdescent.Thecomputed
difficulty accounting for multiple bet types because they
a∗
is shown in Figure 4. As expected, the Kelly criterion
involveallocatingcapitalbetweennon-mutuallyexclusive
keepsbothbetsinitsallocation.
bets. The research presented in this paper addresses this
Then, (9) is solved for
k=
0.75 using the trust-
issue and opens up possibilities for further study, such as
regionconstrainedmethodfrom(Virtanen,Gommers,and
using Lasso penalization to constrain the optimal alloca-
tion to have as many null values as possible for ease of
implementation.
Itisworthnotingthatthisallocationstrategyhaslim-
itations, including the need for reliable estimates of the
probability of each outcome and the returns for each bet
type,whichcanbechallengingtoobtaininthecontextof
horseracing(Benter1994;Silvermann2013).Inthatrespect,
recentdevelopmentshaveshownhowtomodifytheKelly
criterioninordertotaketheuncertaintyinp intoaccount
i
(BakerandMcHale2013;Chu,Wu,andSwartz2018).Other
challenges include the variable odds that depend on the
betsmadebyotherbettorsandthepotentialfornoisefrom
bettorsfollowingthesamestrategywhenplacingbetsatthe
lastminute.
Author contributions: All the authors have accepted
responsibility for the entire content of this submitted
manuscriptandapprovedsubmission.
Researchfunding:Nonedeclared.
Conflictofintereststatement:Theauthorsdeclarenocon-
Figure4: G∞fortwobetsandthreeoutcomes. flictsofinterestregardingthisarticle.

—
42 B.P.JacotandP.V.Mochkovitch:Kellystrategiesfornon-mutuallyexclusivebets
References Kelly,J.L.1956.“ANewInterpretationofInformationRate.”TheBell
SystemTechnicalJournal35:917−26.,
Kempton,C.2011.“HorsePlay:OptimalWagersandtheKelly
Baker,R.D.,andI.G.McHale.2013.“OptimalBettingunderParameter Criterion.UnderSup.ofJohnMorrow.”PhDthesis,Universityof
Uncertainty:ImprovingtheKellyCriterion.”DecisionAnalysis10(3): Washington.
189−99., Maclean,L.C.,E.O.Thorp,andW.T.Ziemba.2011.“TheKellyCapital
Benter,W.1994.“ComputerBasedHorseRaceHandicappingand GrowthInvestmentCriterion.”WorldScientific3,https://doi.org/10
WageringSystems:AReport.”InEfficiencyofRacetrackBetting .1142/7598.
Markets,183−98.Singapore:WorldScientific.. Maclean,L.C.,W.T.Ziemba,andG.Blazenko.1992.“Growthversus
Browne,S.1999.“ReachingGoalsbyaDeadline:Continuous-TimeActive SecurityinDynamicInvestmentAnalysis.”ManagementScience38:
PortfolioManagement.”AdvancesinAppliedProbability31:551−7. 1562−85.,
Busseti,E.,E.K.Ryu,andS.Boyd.2016.“Risk-constrainedKelly Silvermann,N.2013.“OptimalDecisionwithMultipleAgentsofVarying
Gambling.”JournalofInvesting25:118−34.. Performance”.PhDthesis,UCLA.
Chu,D.,Y.Wu,andT.Swartz.2018.“ModifiedKellyCriteria.”Journalof Smoczynski,P.B.,andD.Tomkins.2010.“AnExplicitSolutiontothe
QuantitativeAnalysisinSports14:1−11.. ProblemofOptimizingtheAllocationofaBettor’sWealthwhen
Conn,A.R.,N.I.M.Gould,andP.L.Toint.2000.“TrustRegionMethods.” WageringonHorseRaces.”TheMathematicalScientist35:10−7.
InMOS-SIAMSeriesonOptimization.Philadelphia:Societyfor Thorp,E.O.2006.“TheKellyCriterioninBlackjack,Sports
IndustrialandAppliedMathematics.. Betting,andtheStockMarket.”InHandbookofAssetand
Deza,A.,K.Huang,andM.Metel.2015.“ChanceConstrained LiabilityManagement,1,385−428.Amsterdam:North
OptimizationforParimutuelHorseRaceBetting.”arXiv. Holland.
Deza,A.,K.Huang,andM.Metel.2017.“ManagingLossesinExoticHorse Virtanen,P.,R.Gommers,andT.E.Oliphant.2020.“SciPy1.0:
RaceWagering.”JournaloftheOperationalResearchSociety69: FundamentalAlgorithmsforScientificComputinginPython.”
319−25., NatureMethods17:261−72..
