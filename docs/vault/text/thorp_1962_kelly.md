Chapter9
THEKELLYCRITERIONINBLACKJACKSPORTS BETTING,
ANDTHESTOCKMARKET*
EDWARDO.THORP
EdwardO.ThorpandAssociates,NewportBeach,CA92660,USA
Contents
Abstract 386
Keywords 386
1. Introduction 387
2. Cointossing 388
3. Optimalgrowth:Kellycriterionformulasforpractitioners 392
3.1. Theprobabilityofreachingafixedgoalonorbeforentrials 392
3.2. Theprobabilityofeverbeingreducedtoafractionxofthisinitialbankroll 394
3.3. Theprobabilityofbeingatoraboveaspecifiedvalueattheendofaspecifiednumberof
trials 395
3.4. Continuousapproximationofexpectedtimetoreachagoal 396
3.5. Comparingfixedfractionstrategies:theprobabilitythatonestrategyleadsanotheraftern
trials 396
4. Thelongrun:whenwilltheKellystrategy“dominate”? 398
5. Blackjack 399
6. Sportsbetting 401
7. Wallstreet:thebiggestgame 405
7.1. Continuousapproximation 406
7.2. The(almost)realworld 409
7.3. Thecasefor“fractionalKelly” 411
7.4. Aremarkableformula 414
8. Acasestudy 415
8.1. Theconstraints 416
8.2. Theanalysisandresults 416
8.3. Therecommendationandtheresult 417
8.4. Thetheoryforaportfolioofsecurities 418
* Paperpresentedat:The10thInternationalConferenceonGamblingandRiskTaking,Montreal,June1997,
publishedin:FindingtheEdge:MathematicalAnalysisofCasinoGames,editedbyO.Vancura,J.A.Cor-
nelius,W.R.Eadington,2000.CorrectionsaddedApril20,2005.
HandbookofAssetandLiabilityManagement,Volume1
EditedbyS.A.ZeniosandW.T.Ziemba
©2006PublishedbyElsevierB.V.
DOI:10.1016/S1872-0978(06)01009-X

386 E.O.Thorp
9. MyexperiencewiththeKellyapproach 419
10. Conclusion 420
Acknowledgements 420
AppendixA.IntegralsforderivingmomentsofE ∞ 420
AppendixB.Derivationofformula(3.1) 421
AppendixC.Expectedtimetoreachgoal 423
References 428
Abstract
The central problem for gamblers is to find positive expectation bets. But the gam-
bleralsoneedstoknowhowtomanagehismoney,i.e.,howmuchtobet.Inthestock
market(moreinclusively,thesecuritiesmarkets)theproblemissimilarbutmorecom-
plex. The gambler, who is now an “investor”, looks for “excess risk adjusted return”.
Inboththesesettings,weexploretheuseoftheKellycriterion,whichistomaximize
the expected value of the logarithm of wealth (“maximize expected logarithmic util-
ity”). The criterion is known to economists and financial theorists by names such as
the “geometric mean maximizing portfolio strategy”, maximizing logarithmic utility,
the growth-optimal strategy, the capital growth criterion, etc. The author initiated the
practical application of the Kelly criterion by using it for card counting in blackjack.
Wewillpresentsomeusefulformulasandmethodstoanswervariousnaturalquestions
aboutitthatariseinblackjackandothergamblinggames.Thenweillustrateitsrecent
use in a successful casino sports betting system. Finally, we discuss its application to
the securities markets where it has helped the author to make a thirty year total of 80
billiondollarsworthof“bets”.
Keywords
Kellycriterion,betting,longruninvesting,portfolioallocation,logarithmicutility,
capitalgrowth
JELclassification:C61,D81,G1

Ch.9: TheKellyCriterioninBlackjackSportsBetting,andtheStockMarket 387
1. Introduction
The fundamental problem in gambling is to find positive expectation betting op-
portunities. The analogous problem in investing is to find investments with excess
risk-adjusted expected rates of return. Once these favorable opportunities have been
identified, the gambler or investor must decide how much of his capital to bet. This
is the problem which we consider here. It has been of interest at least since the
eighteenth century discussion of the St. Petersburg Paradox (Feller, 1966) by Daniel
Bernoulli.
One approach is to choose a goal, such as to minimize the probability of total loss
within a specified number of trials, N. Another example would be to maximize the
probabilityofreachingafixedgoalonorbeforeN trials(Browne,1996).
A different approach, much studied by economists and others, is to value money
using a utility function. These are typically definedfor all non-negativereal numbers,
have extended real number values, and are non-decreasing (more money is at least as
goodaslessmoney).SomeexamplesareU(x) xa,0 (cid:2) a < ,andU(x) logx,
= ∞ =
wherelogmeanslog ,andlog0 .Onceautilityfunctionisspecified,theobject
e =−∞
istomaximizetheexpectedvalueoftheutilityofwealth.
Daniel Bernoulli used the utility function logx to “solve” the St. Petersburg Para-
dox. (But his solution does not eliminate the paradox because every utility function
whichisunboundedabove,includinglog,hasamodifiedversionoftheSt.Petersburg
Paradox.) The utility function logx was revisited by Kelly (1956) where he showed
that it had some remarkable properties. These were elaborated and generalized in an
importantpaperbyBreiman(1961).Markowitz(1959)illustratestheapplicationtose-
curities. For a discussion of the Kelly criterion (the “geometric mean criterion”) from
a finance point of view, see McEnally (1986). He also includes additional history and
references.
I was introduced to the Kelly paper by Claude Shannon at M.I.T. in 1960, shortly
afterIhadcreatedthemathematicaltheoryofcardcountingatcasinoblackjack.Kelly’s
criterion was a bet on each trial so as to maximize ElogX, the expected value of
the logarithm of the (random variable) capital X. I used it in actual play and intro-
duced it to the gambling community in the first edition of Beat the Dealer (Thorp,
1962). If all blackjack bets paid even money, had positive expectation and were in-
dependent, the resulting Kelly betting recipe when playing one hand at a time would
be extremely simple: bet a fraction of your current capital equal to your expectation.
This is modified somewhat in practice (generally down) to allow for having to make
some negative expectation “waiting bets”, for the higher variance due to the occur-
renceof payoffs greater thanone to one, andwhen morethan onehand is playedat a
time.
Here are the properties that made the Kelly criterion so appealing. For ease of un-
derstanding, we illustrate using the simplest case, coin tossing, but the concepts and
conclusionsgeneralizegreatly.

| 388 |     |     |     |     |     |     |     |     | E.O.Thorp |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --------- |
2. Cointossing
Imagine that we are faced with an infinitely wealthy opponent who will wager even
moneybetsmadeonrepeatedindependenttrialsofabiasedcoin.Further,supposethat
oneachtrialourwinprobabilityisp >1/2andtheprobabilityoflosingisq 1 p.
= −
OurinitialcapitalisX .Supposewechoosethegoalofmaximizingtheexpectedvalue
0
E(X )afterntrials.Howmuchshouldwebet,B ,onthekthtrial?LettingT 1ifthe
| n   |     |     |     |     |     | k   |     |     | k   |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
=
| kthtrialisawinandT |     |     | 1ifitisaloss,thenX |     |     |     | X T   | B fork | 1,2,3,..., |
| ------------------ | --- | --- | ------------------ | --- | --- | --- | ----- | ------ | ---------- |
|                    |     | k   | = −                |     |     | k = | k 1 + | k k    | =          |
| andX               | X   | n T | B .Then            |     |     |     | −     |        |            |
| n                  | 0   | k 1 | k k                |     |     |     |       |        |            |
|                    | = + | =   |                    |     |     |     |       |        |            |
(cid:20)
|     |     | n        |       |         |          | n   |            |     |     |
| --- | --- | -------- | ----- | ------- | -------- | --- | ---------- | --- | --- |
| E(X | n ) | X 0      | E(B k | T k ) X | 0        | (p  | q)E(B k ). |     |     |
|     | =   | +        |       | =       | +        | −   |            |     |     |
|     |     | (cid:2)k | 1     |         | (cid:2)k | 1   |            |     |     |
|     |     | =        |       |         | =        |     |            |     |     |
Sincethegamehasapositiveexpectation,i.e.,p q >0inthisevenpayoffsituation,
−
then in order to maximize E(X ) we would want to maximize E(B ) at each trial.
|     |     |     |     | n   |     |     |     |     | k   |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
Thus,tomaximizeexpectedgainweshouldbetallofourresourcesateachtrial.Thus
B 1 X 0 andifwewinthefirstbet,B 2 2X 0 ,etc.However,theprobabilityofruinis
| =        |            |     |        |     | =   |     |                             |     |     |
| -------- | ---------- | --- | ------ | --- | --- | --- | --------------------------- | --- | --- |
| givenby1 | pnandwithp |     | <1,lim |     | 1   | pn  | 1soruinisalmostsure.Thusthe |     |     |
n
|     | −   |     |     |     | →∞[ | − ]= |     |     |     |
| --- | --- | --- | --- | --- | --- | ---- | --- | --- | --- |
“bold”criterionofbettingtomaximizeexpectedgainisusuallyundesirable.
Likewise,ifweplaytominimizetheprobabilityofeventualruin(i.e.,“ruin”occurs
ifX k 0onthekthoutcome)thewell-knowngambler’sruinformulainFeller(1966)
=
showsthatweminimizeruinbymakingaminimumbetoneachtrial,butthisunfortu-
natelyalsominimizestheexpectedgain.Thus“timid”bettingisalsounattractive.
This suggests an intermediate strategy which is somewhere between maximizing
E(X ) (and assuring ruin) and minimizing the probability of ruin (and minimizing
n
E(X n )).AnasymptoticallyoptimalstrategywasfirstproposedbyKelly(1956).
Inthecoin-tossinggamejustdescribed,sincetheprobabilitiesandpayoffsforeach
betarethesame,itseemsplausiblethatan“optimal”strategywillinvolvealwayswa-
gering the same fraction f of your bankroll. To make this possible we shall assume
fromhereonthatcapitalisinfinitelydivisible.Thisassumptionusuallydoesnotmatter
muchintheinterestingpracticalapplications.
IfwebetaccordingtoB fX ,where0(cid:2)f (cid:2)1,thisissometimescalled“fixed
|     |     |     | i   | i 1 |     |     |     |     |     |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
|     |     |     | =   | −   |     |     |     |     |     |
fraction”betting.WhereSandF arethenumberofsuccessesandfailures,respectively,
inntrials,thenourcapitalafterntrialsisX X (1 f)S(1 f)F,whereS F n.
|     |     |     |     |     | n   | 0   |     |     |     |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
|     |     |     |     |     |     | =   | + − |     | + = |
Withf intheinterval0 < f < 1,Pr(X n 0) 0.Thus“ruin”inthetechnicalsense
|     |     |     |     |     | =   | =   |     |     |     |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
ofthegambler’sruinproblemcannotoccur.“Ruin”shallhenceforthbereinterpretedto
meanthatforarbitrarilysmallpositiveε,lim Pr(X (cid:2)ε) 1.Eveninthissense,
|     |     |     |     |     | n   |     | n   |     |     |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
|     |     |     |     |     |     | →∞[ | ]=  |     |     |
asweshallsee,ruincanoccurundercertaincircumstances.
Wenotethatsince
1/n
|       | X n       | X            | n   |     |     |     |     |     |     |
| ----- | --------- | ------------ | --- | --- | --- | --- | --- | --- | --- |
| enlog |           |              | ,   |     |     |     |     |     |     |
|       | (cid:12)X | (cid:13) = X |     |     |     |     |     |     |     |
|       | 0         |              | 0   |     |     |     |     |     |     |

Ch.9: TheKellyCriterioninBlackjackSportsBetting,andtheStockMarket 389
thequantity
|     |     |     | X   | 1/n S |     | F   |     |     |     |
| --- | --- | --- | --- | ----- | --- | --- | --- | --- | --- |
n
|     | G n (f) | log |           |              | log(1 | f)  | log(1 | f)  |     |
| --- | ------- | --- | --------- | ------------ | ----- | --- | ----- | --- | --- |
|     |         | =   | (cid:12)X | (cid:13) = n | +     | + n | −     |     |     |
0
measurestheexponentialrateofincreasepertrial.Kellychosetomaximizetheexpected
valueofthegrowthratecoefficient,g(f),where
|     |     |     | X   | 1/n | S   |     | F   |     |     |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
n
|     | g(f) | E   | log       |             | E   | log(1 | f)  | log(1 f) |     |
| --- | ---- | --- | --------- | ----------- | --- | ----- | --- | -------- | --- |
|     |      | =   | (cid:12)X | (cid:13) 7= |  n  | +     | + n | − 7      |     |
0
|     |     | plog(1 |     | f) qlog(1 | f). |     |     |     |     |
| --- | --- | ------ | --- | --------- | --- | --- | --- | --- | --- |
|     |     | =      | +   | +         | −   |     |     |     |     |
Notethatg(f) (1/n)E(logX ) (1/n)logX sofornfixed,maximizingg(f)is
|     |     |     |     |     | n   |     | 0   |     |     |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
|     |     | =   |     |     | −   |     |     |     |     |
thesameasmaximizingElogX n .Weusuallywilltalkaboutmaximizingg(f)inthe
discussionbelow.Notethat
|     |       | p   |     | q   | p   | q f |     |     |     |
| --- | ----- | --- | --- | --- | --- | --- | --- | --- | --- |
|     | g (f) |     |     |     | −   | −   | 0   |     |     |
′
|       |     | = 1 | f −  | 1 f = | (1 f)(1 | f)  | =   |     |     |
| ----- | --- | --- | ---- | ----- | ------- | --- | --- | --- | --- |
|       |     | +   |      | −     | +       | −   |     |     |     |
| whenf |     | f   | p q. |       |         |     |     |     |     |
|       | =   | ∗ = | −    |       |         |     |     |     |     |
Now
|     | g (f) | p/(1 |     | f)2 q/(1 | f)2 | <0  |     |     |     |
| --- | ----- | ---- | --- | -------- | --- | --- | --- | --- | --- |
′′
|     |     | =−  | +   | −   | −   |     |     |     |     |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
so that g(f) ′ is monotone strictly decreasing on 0,1). Also g(0) ′ p q > 0 and
|     |       |     |                                                     |     |     |     | [   | = − |     |
| --- | ----- | --- | --------------------------------------------------- | --- | --- | --- | --- | --- | --- |
| lim | g(f)  |     | .Thereforebythecontinuityofg(f),g(f)hasauniquemaxi- |     |     |     |     |     |     |
|     | f 1 − | ′ = | − ∞                                                 |     |     |     | ′   |     |     |
mum→at f f ,w he reg(f ) plogp qlogq log2>0.Moreover,g(0) 0and
|     |     | ∗   |     | ∗   |     |     |     |     |     |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
|     |     | =   |     | =   |     | +   | +   |     | =   |
lim f q g(f) sothereisauniquenumberf c > 0,where0 < f ∗ < f c < 1,
|     | −   | =   | − ∞ |     |     |     |     |     |     |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
such→tha t g(f ) 0 . The nature of the function g(f) is now apparent and a graph of
c
| g(f)versusf |     | appearsasshowninFigure1. = |     |     |     |     |     |     |     |
| ----------- | --- | -------------------------- | --- | --- | --- | --- | --- | --- | --- |
Thefollowingtheoremrecountstheimportantadvantagesofmaximizingg(f).The
details are omitted here but proofs of (i)–(iii), and (vi) for the simple binomial case
can be found in Thorp (1969); more general proofs of these and of (iv) and (v) are in
Breiman(1961).
Theorem 1. (i) If g(f) > 0, then lim n X n almost surely, i.e., for each M,
|     |        |     |     |     |     | →∞  | = ∞ |     |     |
| --- | ------ | --- | --- | --- | --- | --- | --- | --- | --- |
| Pr  | liminf | X   | >M  | 1;  |     |     |     |     |     |
|     | n      |     | n   |     |     |     |     |     |     |
[ (ii) If g→(f∞) < 0, th ] e = n lim X 0 almost surely; i.e., for each ε > 0,
|     |          |       |         | n       | n       |               |     |         |       |
| --- | -------- | ----- | ------- | ------- | ------- | ------------- | --- | ------- | ----- |
|     |          |       |         |         | →∞      | =             |     |         |       |
| Pr  | limsup   | X     | n <ε    | 1;      |         |               |     |         |       |
|     | [        | n     |         | ] =     |         |               |     |         |       |
|     | (iii)Ifg | (→f)∞ | 0 ,then | l imsup | X       | a.s.andliminf |     | X       | 0a.s. |
|     |          |       |         | n       | n       |               |     | n n     |       |
|     |          | =     |         |         | i→ch∞ma | = ∞           |     | →an∞y = |       |
(iv) Given a strategy Φ ∗ wh xi mi zes ElogX n and o th er “essentially
different” strategy Φ (not necessarily a fixed fractional betting strategy), then
| lim | X                                                       | (Φ )/X | (Φ) | a.s.                 |     |     |                                  |     |     |
| --- | ------------------------------------------------------- | ------ | --- | -------------------- | --- | --- | -------------------------------- | --- | --- |
|     | n                                                       | n ∗    | n   |                      |     |     |                                  |     |     |
|     | (v→)T∞heexpectedtimefo                                  |        |     | = ∞                  |     |     |                                  |     |     |
|     |                                                         |        |     | rt hecurrentcapitalX |     |     | n toreachanyfixedpreassignedgoal |     |     |
| C   | is,asymptotically,leastwithastrategywhichmaximizesElogX |        |     |                      |     |     |                                  | .   |     |
n
(vi)Supposethereturnononeunitbetontheithtrialisthebinomialrandomvari-
able U ; further, suppose that the probability of success is p , where 1/2 < p < 1.
|     | i   |     |     |     |     |     |     | i   | i   |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |

| 390 |     |     |     | E.O.Thorp |
| --- | --- | --- | --- | --------- |
Fig.1.
ThenElogX ismaximizedbychoosingoneachtrialthefractionf p q which
| n               |        |     |     | i∗ = i − i |
| --------------- | ------ | --- | --- | ---------- |
| maximizesElog(1 | f U ). |     |     |            |
i i
+
Part(i)showsthat,exceptforafinitenumberofterms,theplayer’sfortuneX will
n
exceed any fixed bound M when f is chosen in the interval (0,f c ). But, if f > f c ,
part(ii) showsthatruinisalmostsure.Part(iii)demonstratesthatiff f ,X will
= c n
(almost surely) oscillate randomly between 0 and . Thus, one author’s statement
+∞
that X n X 0 as n , when f f e , is clearly contradicted. Parts (iv) and (v)
| →   | → ∞ | =   |     |     |
| --- | --- | --- | --- | --- |
showthattheKellystrategyofmaximizingElogX isasymptoticallyoptimalbytwo
n
important criteria. An “essentially different” strategy is one such that the difference
ElnX ElnX betweentheKellystrategyandtheotherstrategygrowsfasterthan
n∗ − n
thestandarddeviationoflnX lnX ,ensuringP(lnX lnX >0) 1.Part(vi)
|     | n∗  | n   | n∗ n |     |
| --- | --- | --- | ---- | --- |
|     | −   |     | −    | →   |
establishesthevalidityofutilizingtheKellymethodofchoosingf oneachtrial(even
i∗
iftheprobabilitieschangefromonetrialtothenext)inordertomaximizeElogX .
n
Example 2.1. Player A plays against an infinitely wealthy adversary. Player A wins
evenmoneyonsuccessiveindependentflipsofabiasedcoinwithawinprobabilityof
p .53(noties).PlayerAhasaninitialcapitalofX andcapitalisinfinitelydivisible.
| =   |     | 0   |     |     |
| --- | --- | --- | --- | --- |

Ch.9: TheKellyCriterioninBlackjackSportsBetting,andtheStockMarket 391
ApplyingTheorem1(vi),f p q .53 .47 .06.Thus6%ofcurrentcapital
∗
= − = − =
shouldbewageredoneachplayinordertocauseX togrowatthefastestratepossible
n
consistent with zero probability of ever going broke. If Player A continually bets a
fractionsmallerthan6%,X willalsogrowtoinfinitybuttheratewillbeslower.
n
If Player A repeatedly bets a fraction larger than 6%, up to the value f , the same
c
thing applies. Solving the equation g(f) .53log(1 f) .47log(1 f) 0
= + + − =
numerically on a computer yields f .11973 . So, if the fraction wagered is more
c −
=
thanabout12%,theneventhoughPlayerAmaytemporarilyexperiencethepleasureof
afasterwinrate,eventualdownwardfluctuationswillinexorablydrivethevaluesofX
n
towardzero.Calculationyieldsagrowthcoefficientofg(f ) f(.06) .001801so
∗
= =
thatafternsuccessivebetsthelogofPlayerA’saveragebankrollwilltendto.001801n
times as much money as he started with. Setting .001801n log2 gives an expected
=
timeofaboutn 385todoublethebankroll.
=
TheKellycriterioncaneasilybeextendedtounevenpayoffgames.SupposePlayerA
winsbunitsforeveryunitwager.Further,supposethatoneachtrialthewinprobability
isp >0andpb q >0sothegameisadvantageoustoPlayerA.Methodssimilarto
−
thosealreadydescribedcanbeusedtomaximize
g(f) Elog(X /X ) plog(1 bf) qlog(1 f).
n 0
= = + + −
Argumentsusingcalculusyieldf (bp q)/b,theoptimalfractionofcurrentcapital
∗
= −
whichshouldbewageredoneachplayinordertomaximizethegrowthcoefficientg(f).
Thisformulaforf appearedinThorp(1984)andwasthesubjectofanApril1997
∗
discussionontheInternetatStanfordWong’swebsite,http://bj21.com(miscellaneous
freepagessection).Oneclaimwasthatonecanonlylosetheamountbetsotherewas
noreasontoconsiderthe(simple)generalizationofthisformulatothesituationwhere
a unit wager wins b with probability p > 0 and loses a with probability q. Then if
the expectation m bp aq > 0, f > 0 and f m/ab. The generalization
∗ ∗
≡ − =
doesstanduptotheobjection.Onecanbuyoncreditinthefinancialmarketsandlose
muchmorethantheamountbet.Considerbuyingcommodityfuturesorsellingshorta
security(wherethelossispotentiallyunlimited).See,e.g.,ThorpandKassouf(1967)
foranaccountoftheE.L.Bruceshortsqueeze.
Forpuristswhoinsistthatthesepayoffsarenotbinary,considersellingshortabinary
digitaloption.TheseoptionsaredescribedinBrowne(1996).
A criticism sometimes applied to the Kelly strategy is that capital is not, in fact,
infinitely divisible. In the real world, bets are multiples of a minimum unit, such as
$1 or $.01 (penny “slots”). In the securities markets, with computerized records, the
minimum unit can be as small as desired. With a minimum allowed bet, “ruin” in the
standard sense is always possible. It is not difficult to show, however (see Thorp and
Walden,1966)thatiftheminimumbetallowedissmallrelativetothegambler’sinitial
capital, then the probability of ruin in the standard sense is “negligible” and also that
thetheoryhereindescribedisausefulapproximation.ThissectionfollowsRotandoand
Thorp(1992).

| 392 |     |     |     |     | E.O.Thorp |
| --- | --- | --- | --- | --- | --------- |
3. Optimalgrowth:Kellycriterionformulasforpractitioners
SincetheKellycriterionasymptoticallymaximizestheexpectedgrowthrateofwealth,
itisoftencalledtheoptimalgrowthstrategy.Itisinterestingtocompareitwiththeother
fixedfractionstrategies.IwillpresentsomeresultsthatIhavefoundusefulinpractice.
Myobjectistodosoinawaythatissimpleandeasilyunderstood.Theseresultshave
come mostly from sitting and thinking about “interesting questions”. I have not made
athoroughliteraturesearchbutIknowthatsomeoftheseresultshavebeenpreviously
published and in greater mathematical generality. See, e.g., Browne (1996, 1997) and
thereferencestherein.
3.1. Theprobabilityofreachingafixedgoalonorbeforentrials
Wefirstassumecointossing.WebeginbynotingarelatedresultforstandardBrownian
motion.HowardTuckershowedmethisin1974anditisprobablythemostusefulsingle
factIknowfordealingwithdiverseproblemsingamblingandinthetheoryoffinancial
derivatives.
ForstandardBrownianmotionX(t),wehave
|     |                  | (cid:3)0,     | 0(cid:2)t | (cid:2)T |       |
| --- | ---------------- | ------------- | --------- | -------- | ----- |
| P   | sup X(t)         | (at b)        |           |          |       |
|     |                  | − +           |           |          |       |
|     | (cid:14) (cid:8) | 2(cid:9)abN(α |           | (cid:15) |       |
|     | N ( α            | β) e          | β)        |          | (3.1) |
|     | = − −            | + −           | −         |          |       |
whereα a√T andβ b/√T.SeeFigure2.SeeAppendixBforTucker’sderivation
|     | =   | =   |     |     |     |
| --- | --- | --- | --- | --- | --- |
of(3.1).
Inourapplicationa <0,b>0soweexpectlim P(X(t)(cid:3)at b, 0(cid:2)t (cid:2)T)
T +
| 1.  |     |     |     | →∞  |     |
| --- | --- | --- | --- | --- | --- |
=
Letf bethefractionbet.Assumeindependentidenticallydistributed(i.d.d.)trialsY i ,
| i 1,...,n,withP(Y      |     | 1)    | p >1/2,P(Y | 1) q <1/2;alsoassumep | <1  |
| ---------------------- | --- | ----- | ---------- | --------------------- | --- |
| =                      |     | i = = |            | i =− =                |     |
| toavoidthetrivialcasep |     | 1.    |            |                       |     |
=
Fig.2.

Ch.9: TheKellyCriterioninBlackjackSportsBetting,andtheStockMarket 393
Betafixedfractionf,0 < f < 1,ateachtrial.LetV bethevalueofthegambler
k
or investor’s bankroll after k trials, with initial value V . Choose initial stake V 1
0 0
=
(withoutlossofgenerality);numberoftrialsn;goalC >1.
WhatistheprobabilitythatV (cid:3) C forsomek,1 (cid:2) k (cid:2) n?Thisisthesameasthe
k
probabilitythatlogV (cid:3)logC forsomek,1(cid:2)k (cid:2)n.Lettingln log wehave:
k = e
k
V (1 Y f) and
k i
= +
(cid:10)i 1
−
k
lnV ln(1 Y f),
k i
= +
(cid:2)i 1
=
k
ElnV Eln(1 Y f),
k i
= +
(cid:2)i 1
=
k
Var(lnV ) Var ln(1 Y f) ,
k i
= +
(cid:2)i 1 (cid:14) (cid:15)
=
Eln(1 Y f) pln(1 f) qln(1 f) m g(f),
i
+ = + + − ≡ ≡
Var ln(1 Y f) p ln(1 f) 2 q ln(1 f) 2 m2
i
+ = + + − −
(cid:8) (cid:9) p (cid:8) p2 ln( (cid:9) 1 f (cid:8) ) 2 q (cid:9) q2 ln(1 f) 2
= − + + − −
(cid:14) (cid:15)(cid:8) (cid:9) (cid:14) (cid:15)(cid:8) (cid:9)
2pqln(1 f)ln(1 f)
− + −
2 2
pq ln(1 f) 2ln(1 f)ln(1 f) ln(1 f)
= + − + − + −
pq (cid:22) l (cid:8) n (1 f) (cid:9) /(1 f) 2 s2. (cid:8) (cid:9) (cid:23)
= + − ≡
(cid:22) (cid:8) (cid:9)(cid:23)
Driftinntrials:mn.
Varianceinntrials:s2n.
lnV (cid:3)lnC, 1(cid:2)k (cid:2)n, iff
k
k
ln(1 Y f)(cid:3)lnC, 1(cid:2)k (cid:2)n, iff
i
+
(cid:2)i 1
=
k
S ln(1 Y f) m (cid:3)lnC mk, 1(cid:2)k (cid:2)n,
k i
≡ + − −
(cid:2)i 1(cid:8) (cid:9)
=
E(S ) 0, Var(S ) s2k.
k k
= =
WewantProb(S (cid:3)lnC mk, 1(cid:2)k (cid:2)n).
k
−
NowweuseourBrownianmotionformulatoapproximateS byProb(X(t)(cid:3)lnC
n
−
mt/s2, 1 (cid:2) t (cid:2) s2n)whereeachtermofS is approximatedbyanX(t),drift 0and
n

| 394 |     |     |     |     |     |     | E.O.Thorp |
| --- | --- | --- | --- | --- | --- | --- | --------- |
variance s2 (0 (cid:2) t (cid:2) s2, s2 (cid:2) t (cid:2) 2s2, ..., (n 1)s2 (cid:2) t (cid:2) ns2). Note: the
−
approximationisonly“good”for“large”n.
Thenintheoriginalformula(3.1):
T s2n,
=
b lnC,
=
a m/s2,
=−
a√T
| α      | m√n/s,   |     |     |     |     |     |     |
| ------ | -------- | --- | --- | --- | --- | --- | --- |
| =      | =−       |     |     |     |     |     |     |
| β b/√T | lnC/s√n. |     |     |     |     |     |     |
| =      | =        |     |     |     |     |     |     |
Example3.1.
C 2,
=
104,
n
=
p .51,
=
q .49,
=
f .0117,
=
m .000165561,
=
s2 .000136848.
=
Then
P() .9142.
· =
| Example3.2. | Repeatwith |     |     |     |     |     |     |
| ----------- | ---------- | --- | --- | --- | --- | --- | --- |
f .02,
=
then
s2
| m .000200013, |     |     | .000399947 | and | P() | .9214. |     |
| ------------- | --- | --- | ---------- | --- | --- | ------ | --- |
| =             |     | =   |            |     |     | · =    |     |
3.2. Theprobabilityofeverbeingreducedtoafractionx ofthisinitialbankroll
This is a question that is of great concern to gamblers and investors. It is readily an-
swered,approximately,byourpreviousmethods.
Usingthenotationoftheprevioussection,wewantP(V (cid:2)x forsomek, 1(cid:2)k (cid:2)
k
).Similarmethodsyieldthe(muchsimpler)continuousapproximationformula:
∞
| Prob() | e2ab wherea |     | m/s2 | andb | lnx |     |     |
| ------ | ----------- | --- | ---- | ---- | --- | --- | --- |
| · =    |             |     | =−   |      | =−  |     |     |
whichcanberewrittenas
| Prob() | x (2m/s2) | where | meansexponentiation. |     |     |     | (3.2) |
| ------ | --------- | ----- | -------------------- | --- | --- | --- | ----- |
∧
| · = |     |     | ∧   |     |     |     |     |
| --- | --- | --- | --- | --- | --- | --- | --- |

Ch.9: TheKellyCriterioninBlackjackSportsBetting,andtheStockMarket 395
Example3.3.
|     | p .51, | f f ∗   | .02, |     |     |     |     |     |
| --- | ------ | ------- | ---- | --- | --- | --- | --- | --- |
|     | =      | = =     |      |     |     |     |     |     |
|     | 2m/s   | 1.0002, |      |     |     |     |     |     |
=
.
|     | Prob() | x.  |     |     |     |     |     |     |
| --- | ------ | --- | --- | --- | --- | --- | --- | --- |
· =
WewillseeinSection7thatforthelimitingcontinuousapproximationandtheKelly
| optimalfractionf |     | ,P(V | (f )(cid:2)x | forsomek | (cid:3)1) | x.  |     |     |
| ---------------- | --- | ---- | ------------ | -------- | --------- | --- | --- | --- |
|                  |     | ∗ k  | ∗            |          |           |     |     |     |
=
My experience has been that most cautious gamblers or investors who use Kelly
findthefrequencyofsubstantialbankrollreductiontobeuncomfortablylarge.Wecan
see why now. To reduce this, they tend to prefer somewhat less than the full betting
fraction f . This also offers a margin of safety in case the betting situations are less
∗
favorablethanbelieved.Thepenaltyinreducedgrowthrateisnotsevereformoderate
underbetting.WediscussthisfurtherinSection7.
3.3. Theprobabilityofbeingatoraboveaspecifiedvalueattheendofaspecified
numberoftrials
Hecht (1995) suggested setting this probability as the goal and used a computerized
searchmethodtodetermineoptimal(bythiscriterion)fixedfractionsforp q .02
− =
andvariousc,nandspecifiedsuccessprobabilities.
ThisisamucheasierproblemthanthesimilarsoundinginSection3.1.Wehavefor
theprobabilitythatX(T)attheendexceedsthegoal:
1
|     | X(T)(cid:3)aT |          |        |         | ∞          | x2/2T    |     |     |
| --- | ------------- | -------- | ------ | ------- | ---------- | -------- | --- | --- |
|     | P             | b        |        |         | exp        |          | dx  |     |
|     |               | +        | = √2πT | (cid:7) |            | −        |     |     |
|     | (cid:14)      | (cid:15) |        | aT      | b (cid:22) | (cid:23) |     |     |
+
1
|     |     |     |        |               | ∞      | exp u2/2 | du       |     |
| --- | --- | --- | ------ | ------------- | ------ | -------- | -------- | --- |
|     |     |     | = √2πT | (cid:7) aT1/2 | bT 1/2 | −        |          |     |
|     |     |     |        |               | −      | (cid:22) | (cid:23) |     |
+
|        | x/√T |     | bgivesu√T |     |     |       | aT1/2 | 1/2.The |
| ------ | ---- | --- | --------- | --- | --- | ----- | ----- | ------- |
| whereu |      | sox | aT        |     | aT  | bandU |       | bT −    |
|        | =    | =   | +         |     | =   | +     | =     | +       |
integralequals
|     | 1 N aT1/2 | bT  | 1/2 | N   | aT1/2 | bT 1/2 |     |     |
| --- | --------- | --- | --- | --- | ----- | ------ | --- | --- |
|     |           | −   |     |     |       | −      |     |     |
|     | −         | +   | =   | −   | +     |        |     |     |
(cid:14) (cid:15) 1 (cid:14) N(cid:14)(α β) N( (cid:15)α(cid:15) β). (3.3)
|     |     |     | =   | −   | +   | = − | −   |     |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
Forexample(3.1)f .0117andP .7947.Forexample(3.2)P .7433.Example
| (3.1)isfortheHechtoptimalfractionandexample(3.2)isfortheKellyoptimalfraction. |     | =       |     | =   |     |     | =   |     |
| ----------------------------------------------------------------------------- | --- | ------- | --- | --- | --- | --- | --- | --- |
| NotethedifferenceinP                                                          |     | values. |     |     |     |     |     |     |
Our numerical results are consistent with Hecht’s simulations in the instances we
havechecked.
Browne(1996)hasgivenanelegantcontinuousapproximationsolutiontotheprob-
lem:WhatisthestrategywhichmaximizestheprobabilityofreachingafixedgoalCon
orbeforeaspecifiedtimenandwhatisthecorrespondingprobabilityofsuccess?Note

| 396 |     |     |     |     |     |     |     |     | E.O.Thorp |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --------- |
thattheoptimalstrategywillingeneralinvolvebettingvaryingfractions,dependingon
thetimeremainingandthedistancetothegoal.
Asanextremeexample,justtomakethepoint,supposen 1andC 2.IfX <1
0
| thennostrategyworksandtheprobabilityofsuccessis0.Butif1(cid:2)X |     |     |     |     |     |     |     | = = |     |
| --------------------------------------------------------------- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
0 <2oneshould
betatleast2 X ,thusanyfractionf (cid:3)(2 X )/X ,forasuccessprobabilityofp.
|              | −   | 0           |     |      |     | 210− 0 | 0   |                       |     |
| ------------ | --- | ----------- | --- | ---- | --- | ------ | --- | --------------------- | --- |
| Anotherextre |     | meexample:n |     | 10,C |     | 1024,X |     | 1.Thentheonlystrategy |     |
0
|                         |     |     |     | =    | =      | =           |     | = abilityofsuccessisp10 |     |
| ----------------------- | --- | --- | --- | ---- | ------ | ----------- | --- | ----------------------- | --- |
| whichcansucceedistobetf |     |     |     | 1one | verytr | ial.Theprob |     |                         | for |
=
| thisstrategyand0forallothers(ifp |     |     |     |     | <1),includingKelly. |     |     |     |     |
| -------------------------------- | --- | --- | --- | --- | ------------------- | --- | --- | --- | --- |
3.4. Continuousapproximationofexpectedtimetoreachagoal
AccordingtoTheorem1(v),theoptimalgrowthstrategyasymptoticallyminimizesthe
expectedtimetoreachagoal.Hereiswhatthismeans.SupposeforgoalC thatm(C)
isthegreatestlowerboundoverallstrategiesfortheexpectedtimetoreachC.Suppose
t ∗ (C)istheexpectedtimeusingtheKellystrategy.Thenlim C (t ∗ (c)/m(c)) 1.
|     |     |     |     |     |     |     |     | of→tr∞ials | =   |
| --- | --- | --- | --- | --- | --- | --- | --- | ---------- | --- |
The continuous approximation to the expected number to reach th e goal
| C >X | 1is |     |     |     |     |     |     |     |     |
| ---- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
0
=
| n(C,f) |     | (lnC)/g(f) |     |     |     |     |     |     |     |
| ------ | --- | ---------- | --- | --- | --- | --- | --- | --- | --- |
=
wheref isanyfixedfractionstrategy.AppendixChasthederivation.Nowg(f)hasa
unique maximum at g(f ) so n(C,f) has a unique minimum at f f . Moreover,
|     |     |     | ∗   |     |     |     |     | ∗   |     |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
wecanseehowmuchlongerittakes,onaverage,toreachC ifonedeviatesfromf = .
∗
3.5. Comparingfixedfractionstrategies:theprobabilitythatonestrategyleads
anotherafterntrials
Theorem 1(iv) says that wealth using the Kelly strategy will tend, in the long run, to
an infinitely large multiple of wealth using any “essentially different” strategy. It can
beshownthatanyfixedf f isan“essentiallydifferent”strategy.Thisleadstothe
|     |     |     | (cid:15)= | ∗   |     |     |     |     |     |
| --- | --- | --- | --------- | --- | --- | --- | --- | --- | --- |
questionofhowfasttheKellystrategygetsaheadofanotherfixedfractionstrategy,and
moregenerally,howfastonefixedfractionstrategygetsaheadof(orbehind)another.
| IfW | isthenumberofwinsinntrialsandn |     |     |     |     |     | W isthenumberoflosses, |     |     |
| --- | ------------------------------ | --- | --- | --- | --- | --- | ---------------------- | --- | --- |
|     | n                              |     |     |     |     |     | n                      |     |     |
−
| G(f) |     | (W /n)ln(l |     | f) (1 | W   | /n)ln(1 | f)  |     |     |
| ---- | --- | ---------- | --- | ----- | --- | ------- | --- | --- | --- |
|      | =   | n          | +   | +     | −   | n       | −   |     |     |
istheactual(randomvariable)growthcoefficient.
Aswesaw,itsexpectationis
| g(f) |     | E G(f)   | plog(1   |     | f)  | qlog(1 | f)  |     | (3.4) |
| ---- | --- | -------- | -------- | --- | --- | ------ | --- | --- | ----- |
|      | =   |          | =        | +   | +   |        | −   |     |       |
|      |     | (cid:14) | (cid:15) |     |     |        |     |     |       |
andthevarianceofG(f)is
2
| VarG(f) |     | (pq)/n |     | ln (1 | f)/(1 | f)  |     |     | (3.5) |
| ------- | --- | ------ | --- | ----- | ----- | --- | --- | --- | ----- |
|         |     | =      |     | +     |       | −   |     |     |       |
anditfollowsthatG(f),whichhastheformG(f) (cid:14) (cid:15)(cid:22) (cid:14) (cid:15)(cid:23) a( T )/n b,isapproximately
k
|     |     |     |     |     |     |     | =   | +   |     |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
normally distributed with mean g(f) and variance Var(cid:20)G(f). This enables us to give

Ch.9: TheKellyCriterioninBlackjackSportsBetting,andtheStockMarket 397
thedistributionofX andonceagainanswerthequestionofSection3.3.Weillustrate
n
thiswithanexample.
Example3.4.
p .51, q .49, f .02, N 10,000 and
∗
= = = =
s standarddeviationofG(f)
=
g/s f g s Pr(G(f)(cid:2)0)
1.5 .01 .000150004 .0001 .067
1.0 .02 .000200013 .0002 .159
.5 .03 .000149977 .0003 .309
Continuing,wefindthedistributionofG(f ) G(f ).Weconsidertwocases.
2 1
−
Case1.Thesamegame
Hereweassumebothplayersarebettingonthesametrials,e.g.,bettingonthesame
cointosses,oronthesameseriesofhandsatblackjack,oronthesamegameswiththe
sameoddsatthesamesportsbook.Inthestockmarket,bothplayerscouldinvestinthe
same“security”atthesametime,e.g.,ano-loadS&P500indexmutualfund.
Wefind
E G(f ) G(f ) plog (1 f )/(1 f ) qlog (1 f )/(1 f )
2 1 2 1 2 1
− = + + + − −
(cid:14) (cid:15) (cid:14) (cid:15) (cid:14) (cid:15)
and
1 f 1 f 2
2 1
Var G(f ) G(f ) (pq/n) log + −
2 1
− = (cid:12)(cid:5)1 f (cid:6)(cid:5)1 f (cid:6)(cid:13)7
(cid:14) (cid:15) − 2 + 1
whereG(f ) G(f )is approximatelynormallydistributedwiththismeanandvari-
2 1
−
ance.
Case2.Identicallydistributedindependentgames
This corresponds to betting on two different series of tosses with the same coin.
E(G(f ) G(f )) is as before. But now Var(G(f ) G(f )) Var(G(f ))
2 1 2 1 2
− − = +
Var(G(f ))becauseG(f )andG(f )arenowindependent.Thus
1 2 1
1 f 2 1 f 2
2 1
Var G(f ) G(f ) (pq/n) log + log + .
2 1
− = (cid:12) (cid:5)1 f (cid:6)(cid:13) +(cid:12) (cid:5)1 f (cid:6) (cid:13)7
(cid:14) (cid:15) − 2 − 1
Let
1 f 1 f
1 2
a log + , b log + .
= (cid:5)1 f (cid:6) = (cid:5)1 f (cid:6)
1 2
− −
TheninCase1,V (pq/n)(a b)2andinCase2,V (pq/n)(a2 b2)andsince
1 2
= − = +
a,b > 0, V < V as expected. We can now compare the Kelly strategy with other
1 2

398 E.O.Thorp
fixedfractionstodeterminetheprobabilitythatKellyleadsafterntrials.Notethatthis
probability is always greater than 1/2 (within the accuracy limits of the continuous
approximation,whichistheapproximationofthebinomialdistributionbythenormal,
with its well known and thoroughly studied properties) because g(f ) g(f) > 0
∗
−
wheref p q andf f issomealternative.Thiscanfailtobetrueforsmalln,
∗ ∗
= − (cid:15)=
wheretheapproximationispoor.Asanextremeexampletomakethepoint,ifn 1,
=
any f > f beats Kelly with probability p > 1/2. If instead n 2, f > f wins
with probab ∗ ility p2 and p2 > 1/2 if p > 1/√2 . .7071. Also, = f < f win ∗ s with
∗
probability1 p2 and1 p2 > 1/2ifp2 < 1/2, = i.e.,p < 1/√2 .7071.Sowhen
− − =
n 2,Kellyalwayslosesmorethanhalfthetimetosomeotherf unlessp 1/√2.
= =
We now have the formulas we need to explore many practical applications of the
Kellycriterion.
4. Thelongrun:whenwilltheKellystrategy“dominate”?
ThelateJohnLeibwroteseveralarticlesforBlackjackForumwhichwerecriticalofthe
Kellycriterion.Hewasmuchbemusedby“thelongrun”.Whatisitandwhen,ifever,
doesithappen?
Webeginwithanexample.
Example4.1.
p .51, n 10,000,
= =
V ands ,i 1,2,arethevarianceandstandarddeviation,respectively,forSection3.5
i i
Cases 1 and = 2, and R V /V (a2 b2)/(a b)2 so s s √R. Table 1 sum-
2 1 2 1
= = + − =
marizessomeresults.Wecanalsoapproximate√Rwithapowerseriesestimateusing
. . .
only the first term of a and of b: a 2f , b 2f so √R f2 f2/f f .
= 1 = 2 = 9 1 + 2 | 1 − 2 |
The approximate results, which agree extremely well, are 2.236, 3.606 and 1.581, re-
spectively.
The first two rows show how nearly symmetric the behavior is on each side of the
optimal f .02. The column (g g )/s shows us that f .02 only has a .5
∗ 2 1 1 ∗
= − =
standarddeviationadvantageoveritsneighborsf .01andf .03aftern 10,000
= = =
Table1
Comparingstrategies
f1 f2 g2 g1 s1 (g2 g1)/s1 √R
− −
.01 .02 .00005001 .00010000 .50 2.236
.03 .02 .00005004 .00010004 .50 3.604
.03 .01 .00000003 .00020005 .00013346 1.581

Ch.9: TheKellyCriterioninBlackjackSportsBetting,andtheStockMarket 399
Table2
Thelongrun:(g2 g1)/safterntrials
−
f1 f2 n 104 n 4 104 n 16 104 n 106
= = × = × =
.01 .02 .5 1.0 2.0 5.0
.03 .02 .5 1.0 2.0 5.0
.03 .01 .000133 .000267 .000534 .001335
trials.Sincethisadvantageisproportionalto√n,thecolumn(g g )/s fromTable1
2 1 1
−
givestheresultsofTable2.
Thefactor√R inTable1showshowmuchmoreslowlyf dominatesf inCase2
2 1
versusCase1.Theratio(g g )/s is√R timesaslargesothesamelevelofdomi-
2 1 2
−
nancetakesRtimesaslong.Whentherealworldcomparisonsofstrategiesforpractical
reasonsoftenuseCase2comparisonsratherthanthemoreappropriateCase1compar-
isons, the dominance of f is further obscured. An example is players with different
∗
bettingfractionsatblackjack.Case1correspondstobothbettingonthesamesequence
of hands. Case 2 corresponds to them playing at different tables (not the same table,
because Case 2 assumes independence). (Because of the positive correlation between
payoffsonhandsplayedatthesametable,thisisintermediatebetweenCases1and2.)
It is important to understand that “the long run”, i.e., the time it takes for f to
∗
dominatea specifiedneighborbya specifiedprobability,canvary withoutlimit.Each
applicationrequiresaseparateanalysis.IncasessuchasExample4.1,wheredominance
is“slow”,onemightarguethatusingf isnotimportant.Asanargumentagainstthis,
∗
consider two coin-tossing games. In game 1 your edge is 1.0%. In game 2 your edge
is1.1%.Withoneunitbets,afterntrialsthedifferenceinexpectedgainisE E
. 2 − 1 =
.001nwithstandarddeviationsofabout√2nhence(E E )/s .001√n/√2which
2 1
is 1 when n 2 106. So it takes two million trials − to have a = n 84% chance of the
= ×
game2resultsbeingbetterthanthegame1results.Doesthatmeanit’sunimportantto
selectthehigherexpectationgame?
5. Blackjack
Forageneraldiscussionofblackjack,seeThorp(1962,1966),Wong(1994)andGriffin
(1979).TheKellycriterionwasintroducedforblackjackbyThorp(1962).Theanalysis
is more complicated than that of coin tossing because the payoffs are not simply one
toone.Inparticularthevarianceisgenerallymorethan1andtheKellyfractiontends
to be less than for coin tossing with the same expectation. Moreover, the distribution
ofvariouspayoffsdependsontheplayeradvantage.Forinstancethefrequencyofpair
splitting,doublingdown,andblackjacksallvaryastheadvantagechanges.Bybinning
theprobabilityofpayofftypesaccordingtoexanteexpectation,andsolvingtheKelly
equationsonacomputer,astrategycanbefoundwhichisasclosetooptimalasdesired.

| 400 |     |     |     |     |     |     | E.O.Thorp |
| --- | --- | --- | --- | --- | --- | --- | --------- |
Therearesomeconceptualsubtletieswhicharenoteworthy.Toillustratethemwe’ll
simplifytothecointossmodel.
Ateachtrial,wehavewithprobability.5a“favorablesituation”withgainorlossX
perunitbetsuchthatP(X 1) .51,P(X 1) .49andwithprobability.5an
|     |     | =   | =   |     | = − = |     |     |
| --- | --- | --- | --- | --- | ----- | --- | --- |
unfavorable situation with gain or loss Y per unit bet such that P(Y 1) .49 and
| P(Y | 1) .51.WeknowbeforewebetwhetherXorY |     |     |     |     | = = |     |
| --- | ----------------------------------- | --- | --- | --- | --- | --- | --- |
applies.
| =−  | =   |     |     |     |     |     |     |
| --- | --- | --- | --- | --- | --- | --- | --- |
Supposetheplayermustmakesmall“waiting”betsontheunfavorablesituationsin
ordertobeabletoexploitthefavorablesituations.Onthesehewillplace“large”bets.
Weconsidertwocases.
Case1.Betf onunfavorablesituationsandfindtheoptimalf forfavorablesitua-
|     | 0   |     |     |     |     | ∗   |     |
| --- | --- | --- | --- | --- | --- | --- | --- |
tions.Wehave
| g(f) | .5 .51log(1          | f)  | .49log(1 |          | f)             |     |       |
| ---- | -------------------- | --- | -------- | -------- | -------------- | --- | ----- |
|      | =                    | +   | +        |          | −              |     |       |
|      | (cid:14) .5 .49log(1 |     | f )      | .51log(1 | (cid:15) f ) . |     | (5.1) |
|      |                      |     | 0        |          | 0              |     |       |
|      | +                    | +   | +        |          | −              |     |       |
|      | (cid:14)             |     |          |          | (cid:15)       |     |       |
Sincethesecondexpressionin(5.1)isconstant,f maximizesg(f)ifitmaximizesthe
firstexpression,sof ∗ p q .02,asusual.Itiseasytoverifythatwhenthereis
= − =
aspectrumoffavorablesituationsthesamerecipe,f p q fortheithsituation,
|     |     |     |     |     | i∗ = i − | i   |     |
| --- | --- | --- | --- | --- | -------- | --- | --- |
holds.Again,inactualblackjackf wouldbeadjusteddownsomewhatforthegreater
i∗
variance. With an additional constraint such as f i (cid:2) kf , where k is typically some
0
integral multiple of f , representing the betting spread adopted by a prudent player,
0
| thenthesolutionisjustf |     | i (cid:2)min(f | i∗  | ,kf 0 ). |     |     |     |
| ---------------------- | --- | -------------- | --- | -------- | --- | --- | --- |
Curiously, a seemingly similar formulation of the betting problem leads to rather
differentresults.
Case2.Betf infavorablesituationsandaf inunfavorablesituations,0(cid:2)a (cid:2)1.
Now the bet sizes in the two situations are linked and both the analysis and results
aremorecomplex.WehaveaKellygrowthrateof
| g(f) | .5 .51log(1          | f)  | .49log(1 |          | f)             |     |       |
| ---- | -------------------- | --- | -------- | -------- | -------------- | --- | ----- |
|      | =                    | +   | +        |          | −              |     |       |
|      | (cid:14) .5 .49log(1 |     | af)      | .51log(1 | (cid:15) af) . |     | (5.2) |
|      | +                    | +   |          | +        | −              |     |       |
|      | (cid:14)             |     |          |          | (cid:15)       |     |       |
Ifwechoosea 0(nobetinunfavorablesituations)thenthemaximumvalueforg(f)
=
| isatf | ∗ .02,theusualKellyfraction. |     |     |     |     |     |     |
| ----- | ---------------------------- | --- | --- | --- | --- | --- | --- |
=
Ifwemake“waitingbets”,correspondingtosomevalueofa > 0,thiswillshiftthe
valueoff ∗ down,perhapsevento0.Theexpectedgaindividedbytheexpectedbetis
.02(1 a)/(1 a), a (cid:3) 0. If a 0 we get .02, as expected. If a 1, we get 0, as
|     | − + |     | =   |     |     | =   |     |
| --- | --- | --- | --- | --- | --- | --- | --- |
expected: this is a fair game and the Kelly fraction is f 0. As a increases from 0
∗
=
to1the(optimal)Kellyfractionf decreasesfrom.02to0.ThustheKellyfractionfor
∗
favorablesituationsislessinthiscasewhenbetsonunfavorablesituationsreducethe
overalladvantageofthegame.
ArnoldSnydercalledtomyattentionthefactthatWinstonYamashitahad(also)made
this point (March 18, 1997) on the “free” pages, miscellaneous section, of Stanford
Wong’swebsite.

Ch.9: TheKellyCriterioninBlackjackSportsBetting,andtheStockMarket 401
Table3
f versusa
∗
a f a f a f
∗ ∗ ∗
0 .0200 1/3 .0120 .7 .0040
.1 .0178 .4 .0103 .8 .0024
.2 .0154 .5 .0080 .9 .0011
.3 .0128 .6 .0059 1.0 .0000
Forthisexample,wefindthenewf foragivenvalueofa,0 < a < 1,bysolving
∗
g(f) 0.Avalueofa 1/3,forinstance,correspondstoabetof1/3unitonY and
′
= =
1unitonX,abettingrangeof3to1.Theoverallexpectationis.01.Calculationshows
f .012001.Table3showshowf varieswitha.
∗ ∗
=
To understand why Cases 1 and 2 have different f , look first at Equation (5.1).
∗
Thepartofg(f)correspondingtotheunfavorablesituationsisfixedwhenf isfixed.
0
Onlythepartofg(f)correspondingtothefavorablesituationsisaffectedbyvaryingf.
Thuswemaximizeg(f)bymaximizingitoverjustthefavorablesituations.Whatever
the result, it is then reduced by a fixed quantity, the part of g containing f . On the
0
other hand, in Equation (5.2) both parts of g(f) are affected when f varies, because
thefractionaf usedforunfavorablesituationsbearstheconstantratioa tothefraction
f used in favorable situations. Now the first term, for the favorable situations, has a
maximum at f .02, and is approximately “flat” nearby. But the second term, for
=
the unfavorable situations, is negative and decreasing moderately rapidly at f .02.
=
Therefore,itwereducef somewhat,thistermincreasessomewhat,whilethefirstterm
decreases only very slightly. There is a net gain so we find f < .02. The greater a
∗
is, the more important is the effect of this term so the more we have to reduce f to
getf ,asTable3clearlyshows.Whenthereisaspectrumoffavorablesituationsthe
∗
solutionismorecomplexandcanbefoundthroughstandardmultivariableoptimization
techniques.
ThemorecomplexCase2correspondstowhattheseriousblackjackplayerislikely
toneedtodoinpractice.Hewillhavetolimithiscurrentmaximumbettosomemultiple
ofhiscurrentminimumbet.Ashisbankrollincreasesordecreases,thecorresponding
betsizeswillincreaseordecreaseproportionately.
6. Sportsbetting
In1993anoutstandingyoungcomputersciencePh.D.toldmeaboutasuccessfulsports
bettingsystemthathehaddeveloped.UponreviewIwasconvinced.Imadesuggestions
forminorsimplificationsandimprovements.Thenweagreedonafieldtest.Wefound
apersonwhowasextremelylikelytoalwaysberegardedbytheothersportsbettorsas
anovice.Iputupatestbankrollof$50,000andweusedtheKellysystemtoestimate
ourbetsize.

402 E.O.Thorp
Fig.3. BettinglogType2sports.
Fig.4. BettinglogType1sports.
Webeton101daysinthefirstfourandahalfmonthsof1994.Thesystemworksfor
varioussports.TheresultsappearinFigures3and4.After101daysofbets,our$50,000
bankrollhadaprofitof$123,000,about$68,000fromType1sportsandabout$55,000
from Type 2 sports. The expected returns are shown as about $62,000 for Type 1 and
about$27,000forType2.Onemightassigntheadditional$34,000actuallywontoluck.
But this is likely to be at most partly true because our expectation estimates from the
model were deliberately chosen to be conservative. The reason is that using too large
anf andoverbettingismuchmoreseverelypenalizedthanusingtoosmallanf and
∗ ∗
underbetting.

Ch.9: TheKellyCriterioninBlackjackSportsBetting,andtheStockMarket 403
Though $123,000 is a modest sum for some, and insignificant by Wall Street stan-
dards,thesystemperformedaspredictedandpasseditstest.Wewerenevermorethan
a few thousand behind. The farthest we had to invade our bankroll to place bets was
about$10,000.
Our typical expectation was about 6% so our total bets (“action”) were about
$2,000,000 or about $20,000 per day. We typically placed from five to fifteen bets a
dayandbetsrangedfromafewhundreddollarstoseveralthousandeach,increasingas
ourbankrollgrew.
Thoughwehadanetwin,thenetresultsbycasinovariedbychancefromasubstantial
losstoalargewin.Particularlyhardhitwasthe“sawdustjoint”LittleCaesar’s.It“died”
towardstheendofourtestandIsuspectthatsportsbooklossestousmayhaveexpedited
itsdeparture.
One feature of sports betting which is of interest to Kelly users is the prospect of
betting on several games at once. This also arises in blackjack when (a) a player bets
on multiple hands or (b) two or more players share a common bankroll. The standard
techniquesreadilysolvesuchproblems.Weillustratewith:
Example6.1. Supposewebetsimultaneouslyontwoindependentfavorablecoinswith
bettingfractionsf andf andwithsuccessprobabilitiesp andp ,respectively.Then
|     |     | 1 2 |     |     |     |     | 1 2 |     |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
theexpectedgrowthrateisgivenby
| g(f 1 ,f | 2 ) | p 1 p 2 ln(1 | f 1    | f 2 ) | p 1 q 2 ln(1 | f 1 | f 2 ) |     |
| -------- | --- | ------------ | ------ | ----- | ------------ | --- | ----- | --- |
|          | =   |              | + +    | +     |              | +   | −     |     |
|          |     | q p          | ln(1 f | f )   | q q ln(1     | f   | f ).  |     |
|          |     | + 1 2        | −      | 1 + 2 | + 1 2        | −   | 1 − 2 |     |
To find the optimal f and f we solve the simultaneous equations ∂g/∂f 0 and
|     |     | 1∗  | 2∗  |     |     |     | 1   |     |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
=
∂g/∂f 2 0.Theresultis
=
|     | p   | 1 p 2 q | 1 q 2 |     |     |     |     |     |
| --- | --- | ------- | ----- | --- | --- | --- | --- | --- |
| f   | f   | −       | c,    |     |     |     |     |     |
1 2
| +   | = p | 1 p 2 q | 1 q 2 ≡ |     |     |     |     |     |
| --- | --- | ------- | ------- | --- | --- | --- | --- | --- |
+
|     | p   | q q   | p      |     |     |     |     |     |
| --- | --- | ----- | ------ | --- | --- | --- | --- | --- |
| f   | f   | 1 2 − | 1 2 d, |     |     |     |     |     |
1 2
| −   | = p | 1 q 2 q | 1 p 2 ≡ |     |     |     |     |     |
| --- | --- | ------- | ------- | --- | --- | --- | --- | --- |
+
| f 1∗ | (c d)/2, |     | f 2∗ (c | d)/2. |     |     |     | (6.1) |
| ---- | -------- | --- | ------- | ----- | --- | --- | --- | ----- |
| =    | +        |     | =       | −     |     |     |     |       |
These equations pass the symmetry check: interchanging 1 and 2 throughout maps
theequationsetintoitself.
Analternateformisinstructive.Letm i p i q i ,i 1,2sop i (1 m i )/2and
|     |     |     |     |     | = − | =   | = + |     |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
q (1 m )/2.Substitutingin(6.1)andsimplifyingleadsto:
i i
= −
|     | m m  |       | m   | m    |      |     |     |       |
| --- | ---- | ----- | --- | ---- | ---- | --- | --- | ----- |
|     | 1    | 2     |     | 1 2  |      |     |     |       |
| c   | +    | ,     | d   | −    | ,    |     |     |       |
| = 1 | m    | m     | = 1 | m m  |      |     |     |       |
|     | 1    | 2     |     | 1 2  |      |     |     |       |
|     | +    |       | −   |      |      |     |     |       |
|     | m (1 | m2)   |     | m (1 | m2)  |     |     |       |
| f   | 1    | − 2 , | f   | 2    | − 1  |     |     | (6.2) |
| 1∗  |      |       | 2∗  |      |      |     |     |       |
| =   | 1    | m2m2  |     | = 1  | m2m2 |     |     |       |
|     |      | 1 2   |     |      | 1 2  |     |     |       |
|     | −    |       |     | −    |      |     |     |       |
whichshowsclearlythefactorsbywhichthef areeachreducedfromm .Sincethe
|     |     |     |     |     | i∗  |     | ∗i  |     |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
m aretypicallyafewpercent,thereductionfactorsaretypicallyverycloseto1.
i

404 E.O.Thorp
In the special case p p p, d 0 and f f f c/2 (p q)/
1
=
2
= =
∗
=
1∗
=
2∗
= = −
(2(p2 q2)).Lettingm p q thismaybewrittenf m/(1 m2)astheoptimal
∗
+ = − = +
fractiontobetoneachcoinsimultaneously,comparedtof mtobetoneachcoin
∗
=
sequentially.
Our simultaneous sports bets were generally on different games and typically not
numeroussotheywereapproximatelyindependentandtheappropriatefractionswere
only moderately less than the corresponding single bet fractions. Question: Is this al-
waystrueforindependentsimultaneousbets?Simultaneousbetsonblackjackhandsat
different tables are independent but at the same table they have a pairwise correlation
that has been estimated at .5 (Griffin, 1979, p. 142). This should substantially reduce
theKellyfractionperhand.Theblackjackliteraturediscussesapproximationstothese
problems. On the other hand, correlations between the returns on securities can range
from nearly 1 to nearly 1. An extreme correlation often can be exploited to great
−
advantage through the techniques of “hedging”. The risk averse investor may be able
to acquirecombinationsof securities where the expectationsaddand the risks tend to
cancel.Theoptimalbettingfractionmaybeverylarge.
Thenextexampleisasimpleillustrationoftheimportanteffectofcovarianceonthe
optimalbettingfraction.
Example 6.2. We have two favorable coins as in the previous example but now their
outcomes need not be independent. For simplicity assume the special case where the
twobetshavethesamepayoffdistributions,butwithajointdistributionasinTable4.
Nowc m b (1 m)/2sob (1 m)/2 candtherefore0(cid:2)c(cid:2)(1 m)/2.
+ + = + = − − −
Calculation shows Var(X ) 1 m2, Cor(X ,X ) 4c (1 m)2 and
i 1 2
= − = − −
Cor(X ,X ) 4c (1 m)2 /(1 m2). The symmetry of the distribution shows
1 2
= [ − − ] −
thatg(f ,f )willhaveitsmaximumatf f f sowesimplyneedtomaximize
1 2 1 2
= =
g(f) (c m)ln(1 2f) cln(1 2f). The result is f m/(2(2c m)). We
∗
= + + + − = +
see that for m fixed, as c decreases from (1 m)/2 and cor(X ,X ) 1, to 0 and
1 2
− =
cor(X ,X ) (1 m)/(1 m), f for each bet increases from m/2 to 1/2, as in
1 2 ∗
= − − +
Table5.
Table4 Table5
Jointdistributionoftwo“identical”fa- f ∗ increasesasCor(X1,X2)decreases
vorablecoinswithcorrelatedoutcomes
Cor(X1,X2) c f
∗
X1 X2 1 1
: : − 1 (1 m)/2 m/2
1 c m b 0 (1 − m2)/4 m/(1 m2)
1 b + c (1 m)/(1 m) 0 − 1/2 +
− − − +

Ch.9: TheKellyCriterioninBlackjackSportsBetting,andtheStockMarket 405
Itisimportanttonotethatforanexactsolutionoranarbitrarilyaccuratenumerical
approximationto thesimultaneousbetproblem,covarianceorcorrelationinformation
isnotenough.Weneedtousetheentirejointdistributiontoconstructthegfunction.
Westoppedsportsbettingafteroursuccessfultestforreasonsincluding:
(1) ItrequiredapersononsiteinNevada.
(2) Largeamountsofcashandwinningticketshadtobetransportedbetweencasinos.
We believed this was very risky. To the sorrow of others, subsequent events con-
firmedthis.
(3) Itwasnoteconomicallycompetitivewithourotheroperations.
If it becomes possible to place bets telephonically from out of state and to transfer
thecorrespondingfundselectronically,wemaybeback.
7. Wallstreet:thebiggestgame
ToillustrateboththeKellycriterionandthesizeofthesecuritiesmarkets,wereturnto
thestudyoftheeffectsofcorrelationasinExample6.2.Considerthemoresymmetric
andestheticallypleasingpairofbetsU andU ,withjointdistributiongiveninTable6.
1 2
Clearly 0 (cid:2) a (cid:2) 1/2 and Cor(U ,U ) Cor(U ,U ) 4a 1 increases from
1 2 1 2
= = −
1to1asa increasesfrom0to1/2.Findingageneralsolutionfor(f ,f )appears
−
1∗ 2∗
algebraically complicated (but specific solutions are easy to find numerically), which
is why we chose Example 6.2 instead. Even with reduction to the special case m
1
=
m m and the use of symmetry to reduce the problem to finding f f f ,
2
=
∗
=
1∗
=
2∗
a general solution is still much less simple. But consider the instance when a 0 so
=
Cor(U ,U ) 1. Then g(f) ln(1 2mf) which increases without limit as f
1 2
= − = +
increases.Thispairofbetsisa“surething”andoneshouldbetasmuchaspossible.
Thisisasimplifiedversionoftheclassicarbitrageofsecuritiesmarkets:findapair
of securities whichare identicalor “equivalent”and trade at disparate prices. Buy the
relativelyunderpricedsecurityandsellshorttherelativelyoverpricedsecurity,achiev-
ingacorrelationof 1and“lockingin”arisklessprofit.Anexampleoccurredin1983.
−
Myinvestmentpartnershipbought$330millionworthof“old”AT&Tandsoldshort
$332.5millionworthofwhen-issued“new”AT&Tplusthenew“sevensisters”regional
telephonecompanies.Muchofthiswasdoneinasingletradeaspartofwhatwasthen
the largest dollar value block trade ever done on the New York Stock Exchange (De-
cember1,1983).
InapplyingtheKellycriteriontothesecuritiesmarkets,wemeetnewanalyticprob-
lems. A bet on a security typically has many outcomes rather than just a few, as in
Table6
JointdistributionofU1andU2
U1 U2 m2 1 m2 1
: : + −
m1 1 a 1/2 a
+ −
m1 1 1/2 a a
− −

406 E.O.Thorp
mostgamblingsituations.Thisleadstotheuseofcontinuousinsteadofdiscreteprob-
ability distributions. We are led to find f to maximize g(f) Eln(1 fX)
= + =
ln(1 fx)dP(x)whereP(x)isaprobabilitymeasuredescribingtheoutcomes.Fre-
+
q(cid:21)uently the problem is to find an optimum portfolio from among n securities, where
n may be a “large” number. In this case x and f are n-dimension vectors and fx is
theirscalarproduct.Wealsohaveconstraints.Wealwaysneed1 fx > 0soln( )is
+ ·
defined,and f 1 (or some c > 0) to normalizetoa unit(or toa c > 0)invest-
i
=
ment.Thema(cid:20)ximizationproblemisgenerallysolvablebecauseg(f)isconcave.There
maybeotherconstraintsaswellforsomeoralli suchasf (cid:3) 0(noshortselling),or
i
f (cid:2) M or f (cid:3) m (limits amount invested in ith security), or f (cid:2) M (limits
i i i i i
| |
total leverage to meet margin regulations or capital requirements)(cid:20). Note that in some
instancesthereisnotenoughofagoodbetorinvestmenttoallowbettingthefullf ,so
∗
oneisforcedtounderbet,reducingsomewhatboththeoverallgrowthrateandtherisk.
Thisismoreaprobleminthegamingworldthaninthemuchlargersecuritiesmarkets.
Moreontheseproblemsandtechniquesmaybefoundintheliterature.
7.1. Continuousapproximation
There is one technique which leads rapidly to interesting results. Let X be a random
variablewithP(X m s) P(X m s) .5.ThenE(X) m,Var(X) s2.
= + = = − = = =
WithinitialcapitalV ,bettingfractionf,andreturnperunitofX,theresultis
0
V(f) V 1 (1 f)r fX V 1 r f(X r) ,
0 0
= + − + = + + −
(cid:14) (cid:15) (cid:14) (cid:15)
where r is the rate of return on the remaining capital, invested in, e.g., Treasury bills.
Then
g(f) E G(f) E ln V(f)/V Eln 1 r f(X r)
0
= = = + + −
.5(cid:14)ln 1 (cid:15)r f(cid:14)(m(cid:14) r s)(cid:15)(cid:15) .5ln 1(cid:14) r f(m r (cid:15)s) .
= + + − + + + + − −
(cid:14) (cid:15) (cid:14) (cid:15)
Nowsubdividethetimeintervalintonequalindependentsteps,keepingthesamedrift
and the same total variance. Thus m, s2 and r are replaced by m/n, s2/n and r/n,
respectively.WehavenindependentX ,i 1,...,n,with
i
=
P X m/n sn 1/2 P X m/n sn 1/2 .5.
i − i −
= + = = − =
(cid:14) (cid:15) (cid:14) (cid:15)
Then
n
V (f)/V 1 (1 f)r fX .
n 0 i
= + − +
(cid:10)i 1(cid:14) (cid:15)
=
TakingE(log())ofbothsidesgivesg(f).Expandingtheresultinapowerseriesleads
·
to
g(f) r f(m r) s2f2/2 O n 1/2 (7.1)
−
= + − − +
whereO(n 1/2)hasthepropertyn1/2O(n (cid:14) 1/2)is (cid:15) boundedasn .Lettingn
− −
→∞ →∞
in(7.1)wehave
g (f) r f(m r) s2f2/2. (7.2)
∞ ≡ + − −

Ch.9: TheKellyCriterioninBlackjackSportsBetting,andtheStockMarket 407
The limit V V (f) of V (f) as n corresponds to a log normal diffusion
n
|     |     | ≡   | ∞   |     | → ∞ |     |     |     |     |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
process, which is a well-known model for securities prices. The “security” here has
instantaneousdriftratem,variancerates2,andtherisklessinvestmentof“cash”earns
at an instantaneous rate r. Then g (f) in (7.2) is the (instantaneous) growth rate of
∞
capitalwithinvestmentorbettingf ractionf.Thereisnothingspecialaboutourchoice
of the random variable X. Any bounded random variable with mean E(X) m and
|     |     |     | s2  |     |     |     |     |     | =   |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
variance Var(X) will lead to the same result. Note that f no longer needs to
=
belessthanorequalto1.Theusualproblems,withlog()beingundefinedfornegative
·
arguments,havedisappeared.Also,f <0causesnoproblems.Thissimplycorresponds
tosellingthesecurityshort.Ifm < r thiscouldbeadvantageous.Notefurtherthatthe
investor who follows the policy f must now adjust his investment “instantaneously”.
In practice this means adjusting in tiny increments whenever there is a small change
inV.Thisidealizationappearsinoptiontheory.Itiswellknownanddoesnotprevent
thepracticalapplicationofthetheory(BlackandScholes,1973).Ourpreviousgrowth
functionsforfinitesizedbettingstepswereapproximatelyparabolicinaneighborhood
.
off andofteninarangeupto0 (cid:2) f (cid:2) 2f ,wherealsooften2f f .Nowwith
|     | ∗   |     |     |     |     | ∗   |     | ∗ c |     |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
=
| thelimitingcase(7.2),g |     |     | (f)isexactlyparabolicandveryeasytostudy. |     |     |     |     |     |     |
| ---------------------- | --- | --- | ---------------------------------------- | --- | --- | --- | --- | --- | --- |
LognormalityofV(f)∞/V meanslog(V(f)/V )isN(M,S2)distributed,withmean
|     |     |     |     | 0   |     | 0   |     |     |     |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
S2
M g (f)t and variance Var(G (f))t for any time t. From this we can de-
| =   | ∞   |     |     | =   | ∞   |     |     |     |     |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
term ine , for instance, the expec ted capita l growth and the time t required for V(f)
k
to be at least k standard deviations above V . First, we can show by our previous
0
s2f2,
| methods | that | Var(G | (f)) |     | hence | Sdev(G (f)) |     | sf. Solving | t k g |
| ------- | ---- | ----- | ---- | --- | ----- | ----------- | --- | ----------- | ----- |
|         |      |       |      | =   |       |             | =   |             | =     |
| 1/2     |      |       | ∞    | 2   |       | ∞           |     |             | ∞     |
kt Sdev(G (f)) gives t k g hence the expected c apital g rowth t k g , from w hic h
| k       |     | ∞                                       |     |     |     |     |     | ∞   |     |
| ------- | --- | --------------------------------------- | --- | --- | --- | --- | --- | --- | --- |
| wefindt | .Th | eresultsaresum∞marizedinEquations(7.3). |     |     |     |     |     |     |     |
k
|     | f (m | r)/s2, |     | g (f) | r f(m | r) s2f2/2, |     |     |     |
| --- | ---- | ------ | --- | ----- | ----- | ---------- | --- | --- | --- |
∗
|     | =      | −   |         | ∞ = | +   | − − |     |     |     |
| --- | ------ | --- | ------- | --- | --- | --- | --- | --- | --- |
|     | g (f ) | (m  | r)2/2s2 | r,  |     |     |     |     |     |
∗
|     | ∞   | =   | −   | +   |     |     |     |     |     |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
s2f2,
|     | Var G       | (f)             |     | Sdev     | G (f) | sf,      |     |     |       |
| --- | ----------- | --------------- | --- | -------- | ----- | -------- | --- | --- | ----- |
|     | ∞           | =               |     |          | ∞     | =        |     |     |       |
|     | (cid:14)    | (cid:15)2s2f2/g |     | (cid:14) |       | (cid:15) |     |     |       |
|     | t g (f)     | k               |     | ,        |       |          |     |     |       |
|     | k           | =               |     |          |       |          |     |     |       |
|     | ∞           |                 | ∞   |          |       |          |     |     |       |
|     | t k2s2f2/g2 |                 | .   |          |       |          |     |     | (7.3) |
k
|     | =   |     | ∞   |     |     |     |     |     |     |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
Examinationoftheexpressionsfort g (f)andt showthateachoneincreasesasf
|     |     |     |     | k   |     | k   |     |     |     |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
increases,for0(cid:2)f <f wheref isth ∞ epositiverootofs2f2/2 (m r)f r 0
|      |     |     | +   | +   |     |     |     | − − | − = |
| ---- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| andf | >2f | ∗ . |     |     |     |     |     |     |     |
+
Comment: The capital asset pricing model (CAPM) says that the market portfolio
lies on the Markowitz efficient frontier E in the (s,m) plane at a (generally) unique
pointP (s ,m )suchthatthelinedeterminedbyP and(s 0,m r)istangent
|     | =   | 0 0 |     |     |     |     | =   | =   |     |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
toE (atP).TheslopeofthislineistheSharperatioS (m r )/s andfrom(7.3)
0 0 0
|     | S2/2 |     |     |     |     | =   | −   |     |     |
| --- | ---- | --- | --- | --- | --- | --- | --- | --- | --- |
g (f ∗ ) r so the maximum growth rate g ( f ∗ ) de pends, for fixed r, only
| ∞   | =   | +   |     |     |     | ∞   |     |     |     |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
on theSh arperati o.(SeeQuaife(1995).)Againfrom (7.3),f 1whenm r s2
∗
inwhichcasetheKellyinvestorwillselectthemarket portfoliowithoutborrowingor = = +
lending.Ifm > r s2 theKellyinvestorwilluseleverageandifm < r s2 hewill
|     |     | +   |     |     |     |     |     | +   |     |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |

| 408 |     |     |     |     |     |     |     |     | E.O.Thorp |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --------- |
invest partly in T-bills and partly in the market portfolio. Thus the Kelly investor will
dynamicallyreallocateasf changesovertimebecauseoffluctuationsintheforecast
∗
m,r ands2,aswellasinthepricesoftheportfoliosecurities.
s2/2
From (7.3), g (1) m so the portfolios in the (s,m) plane satisfying
|     |     |     | ∞ = | −   |     |     |     |     |     |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
m s2/2 C, where C is a constant, all have the same growth rate. In the contin-
| uousapproximation,theKellyinvestorappearstohavetheutilityfunctionU(s,m) | −   | =   |     |     |     |     |     |     |     |
| ----------------------------------------------------------------------- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
=
m s2/2.Thus,forany(closed,bounded)setofportfolios,thebestportfoliosareex -
−
act lythoseinthesubsetthatmaximizestheoneparameterfamilym s2/2 C.See
|     |     |     |     |     |     |     |     | −   | =   |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
Kritzman(1998),foranelementaryintroductiontorelatedideas.
Example7.1. Thelongrunrevisited.Forthisexampleletr 0.Thenthebasicequa-
=
tions(7.3)simplifyto
|     |     |     | m/s2, |       | s2f2/2, |     |     |     |     |
| --- | --- | --- | ----- | ----- | ------- | --- | --- | --- | --- |
|     | r 0 | f ∗ |       | g (f) | mf      |     |     |     |     |
|     | =   | :   | =     | ∞     | = −     |     |     |     |     |
m2/2s2,
|     | g (f | )   |     |     |     |     |     |     |     |
| --- | ---- | --- | --- | --- | --- | --- | --- | --- | --- |
∗ =
∞
|     | Var G    | (f) | s2f2,    | Sdev | G (f)             | sf. |     |     | (7.4) |
| --- | -------- | --- | -------- | ---- | ----------------- | --- | --- | --- | ----- |
|     |          | ∞   | =        |      | ∞ =               |     |     |     |       |
|     | (cid:14) |     | (cid:15) |      | (cid:14) (cid:15) |     |     |     |       |
How long will it take for V(f ) (cid:3) V with a specified probability? How about
|     |     |     |     |     | ∗ 0 |     |     |     |     |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
V(f /2)?Tofindthetimet neededforV(f)(cid:3)V atthekstandarddeviationslevelof
|                | ∗      |           |     |          |                          | 0   |     |     |       |
| -------------- | ------ | --------- | --- | -------- | ------------------------ | --- | --- | --- | ----- |
| significance(k |        |           | 1,P | 84%;k    | 2,P 98%,etc.)wesolvefort |     |     | t : |       |
|                |        | =         | =   |          | = =                      |     |     | ≡ k |       |
|                | tg (f) | kt1/2Sdev |     | G (f)    | .                        |     |     |     | (7.5) |
|                | ∞      | =         |     | ∞        |                          |     |     |     |       |
|                |        |           |     | (cid:14) | (cid:15)                 |     |     |     |       |
Wegetmoreinsightbynormalizingallf withf .Settingf cf throughout,we
|           |     |     |     |     |     | ∗   |     | ∗   |     |
| --------- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| findwhenr |     | 0   |     |     |     |     | =   |     |     |
=
|     |       |     | m/s2, |           | cm/s2, |     |     |     |     |
| --- | ----- | --- | ----- | --------- | ------ | --- | --- | --- | --- |
|     | r 0   | f ∗ |       | f         |        |     |     |     |     |
|     | =     | :   | =     | =         |        |     |     |     |     |
|     | g (cf | )   | m2 c  | c2/2 /s2, |        |     |     |     |     |
∗
|     | ∞    | =     | −                |          |     |     |     |     |     |
| --- | ---- | ----- | ---------------- | -------- | --- | --- | --- | --- | --- |
|     | Sdev | G (cf | ) (cid:14) cm/s, | (cid:15) |     |     |     |     |     |
∗
|     |          | ∞    | =        |       |     |     |     |     |     |
| --- | -------- | ---- | -------- | ----- | --- | --- | --- | --- | --- |
|     | (cid:14) |      | (cid:15) |       |     |     |     |     |     |
|     | tg (     | cf ) | k2c /(1  | c/2), |     |     |     |     |     |
|     |          | ∗ =  |          | −     |     |     |     |     |     |
∞
|     | t(k,cf | )   | k2s2/ m2(1 | c/2)2 | .   |     |     |     | (7.6) |
| --- | ------ | --- | ---------- | ----- | --- | --- | --- | --- | ----- |
∗
|     |     | =   |          | −   |          |     |     |     |     |
| --- | --- | --- | -------- | --- | -------- | --- | --- | --- | --- |
|     |     |     | (cid:14) |     | (cid:15) |     |     |     |     |
Equations(7.6)containaremarkableresult:V(f) (cid:3) V atthek standarddeviation
0
k2c/(1
level of significance occurs when expected capital growth tg c/2) and
|     |     |     |     |     |     |     | ∞ = | −   |     |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
this result is independent of m and s. For f f (c 1 in (7.6)), this happens for
|     |       |                   |     |     | e2=      | ∗ =    |     |                |     |
| --- | ----- | ----------------- | --- | --- | -------- | ------ | --- | -------------- | --- |
| k   | 1attg | 2correspondingtoV |     |     | V andatk | 2fortg |     | 8corresponding |     |
0
|     | =   | ∞8. = Nowe8 | .   |     | =   | =   | ∞   | =   |     |
| --- | --- | ----------- | --- | --- | --- | --- | --- | --- | --- |
to V V 0 e 2981andata 10% annual(inst antaneous )g rowthrate,ittakes
|     | =   |     | =   |     |     |     |     |     |     |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
80yearstohaveaprobabilityof98%forV (cid:3)V .Ata20%annualinstantaneousrateit
0
takes40years.However,forf f ∗ /2,thenumberfork 1and2aretg 2/3and
|     |     |     |     | =   |     | =   |     | ∞ = |     |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
8/3, respectively, just 1/3 as la rge. So the waiting times for Prob(V (cid:3) V ) to exceed
0
84%and98%become6.7yearsand26.7years,respectively,andtheexpectedgrowth
| rateisreducedto3/4ofthatforf |     |     |     |     | .   |     |     |     |     |
| ---------------------------- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
∗

Ch.9: TheKellyCriterioninBlackjackSportsBetting,andtheStockMarket 409
Comment:FractionalKellyversusKellywhenr 0
=
From Equations (7.6) we see that g (cf )/g (f ) c(2 c), 0 (cid:2) c < ,
∗ ∗
showing how the growth rate relative to∞the maxi∞mum va = ries wit − h c. The relative r ∞ isk
Sdev(G (cf ))/Sdev(G (f )) c and the relative time to achieve the same ex-
∗ ∗
pectedt∞otalgrowthis1/c∞(2 c), = 0 < c < 2.Thustherelative“spread”forthesame
−
expectedtotalgrowthis1/(2 c),0<c<2.Thus,evenbychoosingcverysmall,the
−
spread around a given expected growth cannot be reduced by 1/2. The corresponding
resultsarenotquiteassimplewhenr >0.
7.2. The(almost)realworld
Assumethatpriceschange“continuously”(no“jumps”),thatportfoliosmayberevised
“continuously”,andthatthereare notransactionscosts (marketimpact,commissions,
“overhead”), or taxes (Federal, State, city, exchange, etc.). Then our previous model
applies.
Example7.2. TheS&P500Index.Usinghistoricaldatawemaketheroughestimates
m .11, s .15, r .06. The equationsweneed for r 0 are the generalizations
= = = (cid:15)=
of(7.6)tor 0andf cf ,whichfollowfrom(7.3):
∗
(cid:15)= =
cf c(m r)/s2,
∗
= −
g (cf ) (m r)2 c c2/2 /s2 r,
∗
∞ = − − +
Sdev G (cf(cid:14) ) c(m(cid:14) r)/s,(cid:15)(cid:15)
∗
∞ = −
tg ( (cid:14) cf ) k2c (cid:15)2/ c c2/2 rs2/(m r)2 ,
∗
∞ = − + −
t(k,cf ) k2c2 ( (cid:14) m r)2/s2 (m r)2/s (cid:15)2 c c2/2 r 2 . (7.7)
∗
= − − − +
(cid:14) (cid:15)(cid:24)(cid:14)(cid:14) (cid:15)(cid:14) (cid:15) (cid:15)
If we define m m r, G G r, g g r, then substitution into
Equations(7.7)giv = eEqu − ations(∞7.6 = ),sho∞wi − ngthe ˜∞rel = ation∞be − tweenthetwosets.Italso
showsthatexam2plesandconcl 2 usionsaboutP(V >V )inther 0caseareequivalent
n 0
=
tothoseaboutP(ln(V(t)/V ) > rt)inther 0case.Thuswecancomparevarious
0
(cid:15)=
strategiesversusaninvestmentcompoundingataconstantrisklessrater suchaszero
couponU.S.Treasurybonds.
FromEquations(7.7)andc 1,wefind
=
f 2.22, g (f ) .115, Sdev G (f ) .33,
∗ = ¯ ∞ ∗ = ¯ ∞ ∗ = ¯
tg (f ) .96k2, t 8.32k2years. (cid:14) (cid:15)
∗
∞ = =
Thus, with f 2.22, after 8.32 years the probability is 84% that V > V and
∗ = ¯ n 0
the expected value of log(V /V ) .96 so the median value of V /V will be about
n 0 n 0
e.96 2.61. =
· =
Withtheusualunleveredf 1,andc .45,wefindusing(7.3)
= =
g (1) m s2/2 .09875, Sdev G (1) .15,
∞ = − = ∞ =
tg (1) .23k2, t(k,.45f ) 2.31 (cid:14) k2years (cid:15) .
∗
∞ = =

410 E.O.Thorp
Writingtg h(c)in(7.7)as
∞ =
h(c) k2/ 1/c rs2/ (m r)2c2 1/2
= + − −
(cid:14) (cid:14) (cid:15) (cid:15)
we see that the measure of riskiness, h(c), increases as c increases, at least up to the
pointc 2,correspondingto2f (andactuallybeyond,upto1 1
rs2
).
Writi
=
ngt(k,cf ) t(c)as
∗ +9 + (m
−
r)2
∗
=
t(c) k2 (m r)2/s2 (m r)2/s2 (1 c/2) r/c2
= − − − +
(cid:14) (cid:15)(cid:24)(cid:14) (cid:15)
shows that t(c) also increases as c increases, at least up to the point c 2. Thus for
=
smaller (more conservative) f cf , c (cid:2) 2, specified levels of P(V > V ) are
∗ n 0
=
reachedearlier.Forc < 1,thiscomeswithareductioningrowthrate,whichreduction
isrelativelysmallforf nearf .
∗
Note: During the period 1975–1997 the short term T-bill total return for the year,
a proxy for r if the investor lends (i.e., f < 1), varied from a low of 2.90% (1993)
to a high of 14.71% (1981). For details, see Ibbotson Associates, 1998 (or any later)
Yearbook.
A large well connectedinvestormight be able to borrow at broker’s call plus about
1%,whichmightbeapproximatedbyT-billsplus1%.Thismightbeareasonableesti-
matefortheinvestorwhoborrows(f >1).Forotherstheratesarelikelytobehigher.
Forinstancetheprimeratefrom1975–1997variedfromalowof6%(1993)toahigh
of19%(1981),accordingtoAssociatesFirstCapitalCorporation(1998).
As r fluctuates, we expect m to tend to fluctuate inversely (high interest rates tend
to depress stock prices for well known reasons). Accordingly, f and g will also
∗
fluctuatesothelongtermS&Pindexfundinvestorneedsaprocedureforp∞eriodically
re-estimatingandrevisingf andhisdesiredlevelofleverageorcash.
∗
Toillustratetheimpactofr > r,wherer istheinvestor’sborrowingrate,suppose
b b
r inexample(7.2)isr 2%or.08,achoicebasedontheabovecitedhistoricalvalues
b + . .
forr,whichisintermediatebetween“good”r r 1%,and“poor”r theprime
. b = + b =
rate r 3%. We replace r by r in Equations (7.7) and, if f > 1, f 1.33,
g (f = ) + .100, Sdev(G (f )) b .20, tg (f ) .4k2, t 4 ∗ k2 years. ∗ N = ote how ¯
∗ ∗ ∗
gr∞eatlyf = isreduced. ∞ = ∞ = =
∗
Comment:Taxes
Supposeforsimplicitythatallgainsaresubjecttoaconstantcontinuoustaxrate T
and that all losses are subject to a constant continuous tax refund at the same rate T.
Thinkofthetaxingentities,collectively,asapartnerthatsharesafractionT ofallgains
andlosses.ThenEquations(7.7)become:
cf c(m r)/s2(1 T),
∗
= − −
g (cf ) (m r)2 c c2/2 /s2 r(1 T),
∗
∞ = − − + −
(cid:14) (cid:14) (cid:15)(cid:15)
Sdev G (cf ) c(m r)/s,
∗
∞ = −
(cid:14) (cid:15)

Ch.9: TheKellyCriterioninBlackjackSportsBetting,andtheStockMarket 411
| tg (cf | )   | k2c2/ c | c2/2 | r(1 | T)s2/ | m r2 , |     |     |
| ------ | --- | ------- | ---- | --- | ----- | ------ | --- | --- |
∗
| ∞      | =   | −        | +      | −   |          | −                |     |        |
| ------ | --- | -------- | ------ | --- | -------- | ---------------- | --- | ------ |
|        |     | (cid:14) |        |     | (cid:14) | (cid:15)(cid:15) |     |        |
| t(k,cf | )   | k2c2 ( m | r)2/s2 | (m  | r)2/     | s2 c c2/2        | r(1 | T) 2 . |
∗
|     | =   | −        |     |                                  | −   | −                | +        | −               |
| --- | --- | -------- | --- | -------------------------------- | --- | ---------------- | -------- | --------------- |
|     |     | (cid:14) |     | (cid:15)(cid:24)(cid:14)(cid:14) |     | (cid:15)(cid:14) | (cid:15) | (cid:15) (7.7T) |
Itisinterestingtoseethatcf increasesbythefactor1/(1 T).Forahighincome
∗
−
California resident, the combined state and federal marginal tax rate is 45% so this
factoris1/.55 1.82.Theamplificationofcf leadstothesamegrowthrateasbefore
∗
exceptforareductionbyrT.TheSdevisunchangedandt(k,cf = )isincreasedslightly.
∗
However, as a practical matter, the much higher leverage needed with a high tax rate
is typically not allowed under the margin regulation or is not advisable because the
inability to continuously adjust in the real world creates dangers that increase rapidly
withthedegreeofleverage.
7.3. Thecasefor“fractionalKelly”
Figure 5 shows three g curves for the true m m .5m , 1.0m and 1.5m , where
|     |     |     |     |     |     | t e | e   | e   |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
|     |     |     |     |     | :   | =   |     |     |
m e istheestimatedvalueofm.Theverticallinesandtheslantingarrowsillustratethe
reduction in g for the three choices of: f .5f , f and 1.5f . For example with
|     |     |     |     |     | =   | e∗ e∗ | e∗  |     |
| --- | --- | --- | --- | --- | --- | ----- | --- | --- |
f .5f or “half Kelly”, we have no loss and achieve the maximum g .25, in
e∗
| =   |     |     |     |     |     |     |     | =   |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
casem t .5m e .Butifm t m e theng .75,alossof.25andifm t 1.5m e then
| =   |     |     | =   |     | =   |     |     | =   |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
g 1.25 , a loss of 1.0, wh ere all g are in units of m2/2s2. This is indi cated both by
e
=
LOSS 1 andLOSS 2 ontheverticallineabovef/f e∗ .5,andbythetwocorresponding
=
arrowswhichleadupward,andinthiscasetotheright,fromthisline.Adisasteroccurs
when m .5m but we choose f 1.5f . This combines overbetting f by 50%
| t   | e   |     |     |     | e∗  |     |     | e∗  |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
|     | =   |     |     | =   |     |     |     |     |
with the overestimate of m 2m . Then g .75 and we will be ruined. It is still
|     |     | e   | =   | t   | = − |     |     |     |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
badtochoosef f whenm .5m fortheng 0andwesufferincreasinglywild
|     |     | e∗  | t   | e   |     |     |     |     |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
|     | =   |     | =   |     |     | =   |     |     |
oscillations, both up and down, around our initial capital. During a large downward
oscillationexperienceshowsthatbettorswillgenerallyeitherquitorbeeliminatedbya
minimumbetsizerequirement.
Somelessonshereare:
(1) Totheextentm isanuncertainestimateofm ,itiswisetoassumem < m and
|           |     | e                  |     |     |           | t   |     | t e |
| --------- | --- | ------------------ | --- | --- | --------- | --- | --- | --- |
| tochoosef | <f  | byenoughtopreventg |     |     | (cid:2)0. |     |     |     |
e∗
Estimates of m in the stock market have many uncertainties and, in cases of
e
forecast excess return, are more likely to be too high than too low. The tendency
istoregresstowardsthemean.Securitiespricesfollowa“non-stationaryprocess”
wheremandsvarysomewhatunpredictablyovertime.Theeconomicsituationcan
changeforcompanies,industries,ortheeconomyasawhole.Systemsthatworked
may be partly or entirely based on data mining so m may be substantially less
t
thanm e .Changesinthe“rules”suchascommissions,taxlaws,marginregulations,
insider trading laws, etc., can also affect m . Systems that do work attract capital,
t
whichtendstopushexceptionalm downtowardsaveragevalues.Thedriftdown
t
| meansm | >m  | islikely. |     |     |     |     |     |     |
| ------ | --- | --------- | --- | --- | --- | --- | --- | --- |
|        | e   | t         |     |     |     |     |     |     |

412 E.O.Thorp
Fig.5. Penaltiesforchoosingf
=
fe
(cid:15)=
f
∗=
ft.
Sportsbettinghasmuchthesamecaveatsasthesecuritiesmarkets,withitsown
differencesindetail.Ruleschanges,forinstance,mightinclude:addingexpansion
teams; the three point rule in basketball; playing overtime sessions to break a tie;
changingtypesofbats,balls,gloves,racquetsorsurfaces.
Blackjackdiffersfromthesecuritiesandsportsbettingmarketsinthattheprob-
abilitiesofoutcomescaninprinciplegenerallybeeithercalculatedorsimulatedto
anydesireddegreeofaccuracy.Butevenherem islikelytobeatleastsomewhat
t
lessthanm .Considerplayerfatigueanderrors,calculationalerrorsandmistakes
e
inapplyingeitherblackjacktheoryorKellytheory(e.g.,calculatingf correctly,
∗
forwhichsomeoftheissueshavebeendiscussedabove),effectsofafixedshuffle
point,non-randomshuffling,preferentialshuffling,cheating,etc.
(2) Subject to (1), choosing f in the range .5f (cid:2) f < f offers protection against
e∗ e∗
g (cid:2)0withareductionofgthatislikelytobenomorethan25%.

Ch.9: TheKellyCriterioninBlackjackSportsBetting,andtheStockMarket 413
Example7.3. Thegreatcompounder.In1964ayounghedgefundmanageracquireda
substantialinterestinasmallNewEnglandtextilecompanycalledBerkshireHathaway.
Thestocktradedthenat20.In1998ittradedat70,000,amultipleof3500,andanannu-
alizedcompoundgrowthrateofabout27%,oraninstantaneousrateof24%.Theonce
younghedgefundmanagerWarrenBuffettisnowacknowledgedasthegreatestinvestor
ofourtime,andtheworld’ssecondrichestman.YoumayreadaboutBuffettinBuffett
andClark(1997),Hagstrom(1994,2004),Kilpatrick(1994)andLowenstein(1995).If,
asIwas,youwerefortunateenoughtomeetBuffettandidentifytheBerkshireopportu-
nity,whatstrategydoesourmethodsuggest?Assume(thesomewhatsmallerdriftrate)
m .20, s .15, r .06. Note: Plausible arguments for a smaller future drift rate
|     | =   | =   | =   |     |     |     |     |     |     |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
includeregressiontowardsthemean,theincreasingsizeofBerkshire,andriskfromthe
aging of management. A counter-argument is that Berkshire’s compounding rate has
been as high in its later years as in its earlier years. However, the S&P 500 Index has
performedmuchbetterinrecentyearssothespreadbetweenthegrowthratesoftheIn-
dexandofBerkshirehasbeensomewhatless.So,ifweexpecttheIndexgrowthrateto
reverttowardsthehistoricalmean,thenweexpectBerkshiretodosoevenmore.From
Equations(7.3)or(7.7),
|     | f 6.22, |           | g (f ) | .495,          | Sdev | G        | (f ) .93, |     |     |
| --- | ------- | --------- | ------ | -------------- | ---- | -------- | --------- | --- | --- |
|     | ∗       | ¯         | ∗      | ¯              |      |          | ∗ ¯       |     |     |
|     | =       |           | ∞      | =              |      | ∞        | =         |     |     |
|     | tg (f   | ) 1.76k2, |        | t 3.54k2years. |      | (cid:14) | (cid:15)  |     |     |
∗
|     | ∞   | =   |     | =   |     |     |     |     |     |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
.
Compare this to the unlevered portfolio, where f 1 and c 1/6.22 .1607. We
|     |     |     |     |     |     | =   | =   | ¯ = |     |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
find:
|     | f 1,    | g       | (f) .189, |           | Sdev G        | (f)      | .15, |     |     |
| --- | ------- | ------- | --------- | --------- | ------------- | -------- | ---- | --- | --- |
|     | =       |         | =         |           |               |          | =    |     |     |
|     |         | ∞       |           |           |               | ∞        |      |     |     |
|     | t g (f) | .119k2, |           | t .63k2ye | (cid:14) ars. | (cid:15) |      |     |     |
|     | k       |         |           | k         |               |          |      |     |     |
|     | ∞       | =       |           | =         |               |          |      |     |     |
Leveragetothelevel6.22wouldbeinadvisablehereintherealworldbecausesecu-
¯
ritiespricesmaychangesuddenlyanddiscontinuously.InthecrashofOctober,1987,
the S&P 500 index dropped 23% in a single day. If this happened at leverage of 2.0,
thenewleveragewouldsuddenlybe77/27 2.85beforereadjustmentbysellingpart
=
of the portfolio. In the case of Berkshire, which is a large well-diversified portfolio,
supposewechosetheconservativef 2.0.Notethatthisisthemaximuminitiallever-
=
age allowed “customers” under current regulations. Then g (2) .295. The values
=
in 30 years for median V /V are approximately: f 1,∞V /V 288; f 2,
|          |               |     |        | 0         |         |                   |             | 0           |             |
| -------- | ------------- | --- | ------ | --------- | ------- | ----------------- | ----------- | ----------- | ----------- |
|          |               |     | 6∞.22, |           |         | 106.              | = d∞ifferen | =           | =           |
| V        | /V 0 6,974;   | f   |        | V /V 0    | 2.86    |                   | S o the     | ces in      | resul ts of |
| le∞verag | =             |     | = ¯    | gen∞erati | =       | ×                 |             |             |             |
|          | in gareenormo |     | usina  | on        | .(Note: | ArtQuaifereportss |             | .24for1980– |             |
=
1997.Thereaderisinvitedtoexploretheexamplewiththischange.)
The results of Section 3 apply directly to this continuous approximation model of
a (possibly) leveraged securities portfolio. The reason is that both involve the same
“dynamics”,namelylogG (f)isapproximatedas(scaled)Brownianmotionwithdrift.
n
So we can answer the same questions here for our portfolio that were answered in
Section3forcasinobetting.Forinstance(3.2)becomes
|     | Prob V(t)/V | (cid:2)x | forsomet |          | x 2g     | /Var(G | )        |     | (7.8) |
| --- | ----------- | -------- | -------- | -------- | -------- | ------ | -------- | --- | ----- |
|     |             | 0        |          | =        | ∧        |        |          |     |       |
|     |             |          |          |          |          | ∞      | ∞        |     |       |
|     | (cid:14)    |          |          | (cid:15) | (cid:14) |        | (cid:15) |     |       |

414 E.O.Thorp
where means exponentiation and 0 < x < 1. Using (7.4), for r 0 and f f ,
∗
∧ = =
2g /Var(G ) 1sothissimplifiesto
∞ ∞ =
Prob() x. (7.9)
· =
Compare with Example 3.3 For 0 < r < m and f f the exponent of x in (7.9)
∗
becomes1 2rs2/(m r)2 andhasapositivefirstd = erivativeso,asr increases,P()
+ − ·
decreasessince0<x <1,tendingto0asr tendstom,whichiswhatweexpect.
7.4. Aremarkableformula
In earlier versions of this chapter the exponent in Equations (3.2), (7.8) and (7.9)
were off by a factor of 2, which I had inadvertently dropped during my derivation.
Subsequently Don Schlesinger posted (without details) two more general continuous
approximation formulas for the r 0 case on the Internet at www.bjmath.com dated
=
June19,1997.
If V is the initial investment and y > 1 > x > 0 then for f the probability that
0 ∗
V(t)reachesyV beforexV is
0 0
Prob V(t, f )reachesyV beforexV (1 x)/ 1 (x/y) (7.10)
∗ 0 0
= − −
(cid:14) (cid:15) (cid:14) (cid:15)
andmoregenerally,forf cf ,0<c<2,
∗
=
Prob V(t, cf )reachesyV beforexV
∗ 0 0
(cid:14) (cid:15)
1 x (2/c 1) 1 (x/y) (2/c 1) (7.11)
∧ ∧
= − − − −
(cid:8) (cid:9)(cid:24)(cid:8) (cid:9)
where meansexponentiation.
∧
Clearly (7.10) follows from (7.11) by choosing c 1. The r 0 case of our
= =
Equation (7.8) follows from (7.11) and the r 0 case of our Equation (7.9) follows
=
from (7.10). We can derive a generalizationof (7.11) by using the classical gambler’s
ruin formula (Cox and Miller, 1965, p. 31, Equation (2.0)) and passing to the limit
as step size tends to zero (Cox and Miller, 1965, pp. 205–206), where we think of
log(V(t,f)/V )asfollowingadiffusionprocesswithmeang andvariancev(G ),
0
initialvalue0,andabsorbingbarriersatlogy andlogx.There ∞ sultis ∞
Prob V(t,cf )reachesyV beforexV 1 x a / 1 (x/y) a (7.12)
∗ 0 0 ∧ ∧
=[ − ] −
(cid:14) (cid:15) (cid:8) (cid:9)
wherea 2g /V(G ) 2M/V whereM andV arethedriftandvariance,respec-
= ∞ ∞ =
tively,ofthediffusionprocessperunittime.Alternatively,(7.12)isasimplerestatement
of the known solution for the Wiener process with two absorbing barriers (Cox and
Miller,1965,Example5.5).
As Schlesinger notes, choosing x 1/2 and y 2 in (7.10) gives Prob(V(t,f )
∗
= =
doublesbeforehalving) 2/3.Nowconsideragamblerorinvestorwhofocusesonly
onvaluesV 2nV ,n = 0, 1, 2,...,multiplesofhisinitialcapital.Inlogspace,
n 0
= = ± ±
log(V /V ) nlog2sowehavearandomwalkontheintegermultiplesoflog2,where
n 0
=

Ch.9: TheKellyCriterioninBlackjackSportsBetting,andtheStockMarket 415
theprobabilityofanincreaseisp 2/3andofadecrease,q 1/3.Thisgivesusa
|     |     |     | =   |     |     | =   |     |
| --- | --- | --- | --- | --- | --- | --- | --- |
convenientcompactvisualizationoftheKellystrategy’slevelofrisk.
Ifinsteadwechoosec 1/2(“halfKelly”),Equation(7.11)givesProb(V(t,f /2)
∗
=
doublesbeforehalving) 8/9 yet the growth rate g (f ∗ /2) .75g (f ∗ ) so “half
|     |     | =   |     |     | ∞   | = ∞ |     |
| --- | --- | --- | --- | --- | --- | --- | --- |
Kelly”has3/4thegrowthratebutmuchlesschanceofabigloss.
AsecondusefulvisualizationofcomparativeriskcomesfromEquation(7.8)which
gives
| Prob | V(t,cf )/V | (cid:2)x forsomet |     | x (2/c   | 1). |     | (7.13) |
| ---- | ---------- | ----------------- | --- | -------- | --- | --- | ------ |
|      | ∗          | 0                 |     | ∧        |     |     |        |
|      |            |                   |     | =        | −   |     |        |
|      | (cid:14)   |                   |     | (cid:15) |     |     |        |
For c 1 we had Prob() x and for c 1/2 we get Prob() x3. Thus “half
| =   |     | · = |     | =   |     | · = |     |
| --- | --- | --- | --- | --- | --- | --- | --- |
Kelly”hasamuchlessenedlikelihoodofseverecapitalloss.Thechanceofeverlosing
halfthe starting capitalis 1/2for f f but only1/8 for f f /2. Mygambling
|     |     |     |     | ∗   |     | ∗   |     |
| --- | --- | --- | --- | --- | --- | --- | --- |
and investment experience, as well as = reports from numerous = blackjack players and
teams,suggeststhatmostpeoplestronglyprefertheincreasedsafetyandpsychological
comfortof“halfKelly”(orsomenearbyvalue),inexchangeforgivingup1/4oftheir
growthrate.
8. Acasestudy
In the summer of 1997 the XYZ Corporation (pseudonym) received a substantial
amount of cash. This prompted a review of its portfolio, which is shown in Table 7
in the column 8/17/97. The portfolio was 54% in Biotime, ticker BTIM, a NASDAQ
biotechnologycompany.Thiswasduetoexistingandhistoricalrelationshipsbetween
peopleinXYZCorp.andinBTIM.XYZ’sofficersanddirectorswereveryknowledge-
Table7
Statisticsforlogsofmonthlywealthrelatives,3/31/92through6/30/97
|         |                   |     | Berkshire |     | BioTime | SP500 | T-bills |
| ------- | ----------------- | --- | --------- | --- | ------- | ----- | ------- |
| Monthly | Mean              |     | .0264     |     | .0186   | .0146 | .0035   |
|         | Standarddeviation |     | .0582     |     | .2237   | .0268 | .0008   |
| Annual  | Mean              |     | .3167     |     | .2227   | .1753 | .0426   |
|         | Standarddeviation |     | .2016     |     | .7748   | .0929 | .0028   |
| Monthly | Covariance        |     | .0034     |     | .0021   | .0005 | 1.2E 06 |
|         |                   |     |           |     | −       |       | −       |
.0500 .0001 3.2E 05
|     |     |     |     |     |     | −   | −   |
| --- | --- | --- | --- | --- | --- | --- | --- |
.0007 5.7E 06
−
6.7E 07
−
| Monthly | Correlation |     | 1.0000 |     | .1581 | .2954 | .0257 |
| ------- | ----------- | --- | ------ | --- | ----- | ----- | ----- |
−
|     |     |     |     |     | 1.0000 | .0237 | .1773 |
| --- | --- | --- | --- | --- | ------ | ----- | ----- |
−
|     |     |     |     |     |     | 1.0000 | .2610 |
| --- | --- | --- | --- | --- | --- | ------ | ----- |
1.0000

416 E.O.Thorp
ableaboutBTIMandfelttheywereespeciallyqualifiedtoevaluateitasaninvestment.
TheywishedtoretainasubstantialpositioninBTIM.
TheportfolioheldBerkshireHathaway,tickerBRK,havingfirstpurchaseditin1991.
8.1. Theconstraints
Dr.QuaifedeterminedtheKellyoptimalportfolioforXYZCorp.subjecttocertaincon-
straints.ThelistofallowablesecuritieswaslimitedtoBTIM,BRK,theVanguard500
(S&P 500) Index Fund, and T-bills. Being short T-bills was used as a proxy for mar-
gindebt.TheXYZbrokeractuallychargesabout2%more,whichhasbeenignoredin
thisanalysis.ThesimpleCAPM(capitalassetpricingmodel)suggeststhattheinvestor
only need consider the market portfolio (for which the S&P 500 is being substituted
here,withwellknowncaveats)andborrowingorlending.BothQuaifeandtheauthor
wereconvincedthatBRKwasandisasuperioralternativeandtheirknowledgeabout
andlongexperiencewithBRKsupportedthis.
XYZ Corp. was subject to margin requirements of 50% initially and 30% mainte-
nance,meaningforaportfolioofsecuritiespurchasedthatinitialmargindebt(money
lentbythebroker)waslimitedto50%ofthevalueofthesecurities,andthatwhenever
thevalueoftheaccountnetofmargindebtwaslessthan30%ofthevalueofthesecu-
ritiesowned,thensecuritieswouldhavetobesolduntilthe30%figurewasrestored.
InadditionXYZCorp.wishedtocontinuewitha“significant”partofitsportfolioin
BTIM.
8.2. Theanalysisandresults
Using monthly data from 3/31/92 through 6/30/97, a total of 63 months, Quaife finds
themeans,covariances,etc.giveninTable7.
NotefromTable7thatBRKhasahighermeanandalowerstandarddeviationthan
BTIM, hence we expect it to be favored by the analysis. But note also the negative
correlation with BTIM, which suggests that adding some BTIM to BRK may prove
advantageous.
UsingthestatisticsfromTable7,Quaifefindsthefollowingoptimalportfolios,under
variousassumptionsaboutborrowing.
Asexpected,BRKisimportantandfavoredoverBTIMbutsomeBTIMaddedtothe
BRKisbetterthannone.
Ifunrestrictedborrowingwerealloweditwouldbefoolishtochoosethecorrespond-
ingportfolio inTable 8. The various underlyingassumptionsare onlyapproximations
with varying degrees of validity: Stock prices do not change continuously; portfo-
lios can’t be adjusted continuously; transactions are not costless; the borrowing rate
is greater than the T-bill rate; the after tax return, if different, needs to be used; the
process which generates securities returns is not stationary and our point estimates of
the statistics in Table 7 are uncertain. We have also noted earlier that because “over-

Ch.9: TheKellyCriterioninBlackjackSportsBetting,andtheStockMarket 417
Table8
Optimalportfolioallocationswithvariousassumptionsaboutborrowing
Securityfraction
| Security  | Noborrowing | 50%margin | Unrestrictedborrowing |
| --------- | ----------- | --------- | --------------------- |
| Berkshire | .63         | 1.50      | 6.26                  |
| BioTime   | .37         | .50       | 1.18                  |
| S&P500    | .00         | .00       | 12.61                 |
| T-bills   | .00         | 1.00      | 19.04                 |
|           |             | −         | −                     |
Portfoliogrowthrate
| Mean              | .36 | .62 | 2.10 |
| ----------------- | --- | --- | ---- |
| Standarddeviation | .29 | .45 | 2.03 |
betting” is much more harmful than underbetting, “fractional Kelly” is prudent to the
extenttheresultsoftheKellycalculationsreflectuncertainties.
In fact, the data used comes from part of the period 1982–1997, the greatest bull
marketinhistory.Wewouldexpectreturnsinthefuturetoregresstowardsthemeanso
the means in Table 7 are likely to be overestimates of the near future. The data set is
necessarilyshort,whichintroducesmoreuncertainty,becauseitislimitedbytheamount
ofBTIMdata.Asasensitivitytest,Quaifeusedconservative(mean,std.dev.)valuesfor
thepricerelatives(nottheirlogs)forBRKof(1.15,.20),BTIMof(1.15,1.0)andthe
S&P 500 from 1926–1995 from Ibbotson (1998) of (1.125, .204) and the correlations
fromTable7.Theresultwasfractionsof1.65,.17,.18and 1.00respectivelyforBRK,
−
BTIM,S&P500andT-bills.Themeangrowthratewas.19anditsstandarddeviation
was.30.
8.3. Therecommendationandtheresult
The50%marginportfolioreallocationsofTable8wererecommendedtoXYZCorp.’s
board on 8/17/97 and could have been implemented at once. The board elected to do
nothing. On 10/9/97 (in hindsight, a good sale at a good price) it sold some BTIM
and left the proceeds in cash (not good). Finally on 2/9/98 after a discussion with
both Quaife and the author, it purchased 10 BRK (thereby gaining almost $140,000
by3/31/98,asithappened).Theactualpolicy,ledtoanincreaseof73.5%.Whatwould
have happened with the recommended policy with no rebalance and with one rebal-
ance on 10/6/97? The gains would have been 117.6% and 199.4%, respectively. The
gains over the suboptimal board policy were an additional $475,935 and $1,359,826,
respectively.
Theoptimalpolicydisplaysthreeimportantfeaturesinthisexample:theuseoflever-
age,theinitialallocationoftheportfolio,andpossiblerebalancing(reallocation)ofthe
portfolio over time. Each of these was potentially important in determining the final

| 418 |     |     |     |     |     |     |     |     | E.O.Thorp |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --------- |
result.Thepotentialimpactofcontinuouslyrebalancingtomaintainmaximummargin
isillustratedinThorpandKassouf(1967),AppendixA,TheAvalancheEffort.
The large loss from the suboptimal policy was much more than what would have
beenexpectedbecauseBRKandBTIMappreciatedremarkably.In.62years,BRKwas
up 60.4% and BTIM was up 62.9%. This tells us that—atypically—in the absence of
rebalancing, the relative initial proportions of BRK and BTIM did not matter much
overtheactualtimeperiod.However,rebalancingtoadjusttherelativeproportionsof
BRK and BTIM was important, as the actual policy’s sale of some BTIM on 10/9/97
illustrated.Also,rebalancingwasimportantforadjustingthemarginlevelasprices,in
thisinstance,roserapidly.
Table8illustrateswhatwemighthavenormallyexpectedtogainbyusing50%mar-
gin, rather than no margin. We expect the difference in the medians of the portfolio
distributionstobe$1,080,736 exp(.62 .62) exp(.36 .62) $236,316or21.9%
|     |     |     |     | [   | ×   | −   | × ]= |     |     |
| --- | --- | --- | --- | --- | --- | --- | ---- | --- | --- |
whichisstilllarge.
8.4. Thetheoryforaportfolioofsecurities
Consider first the unconstrained case with a riskless security (T-bills) with portfolio
fraction f and n securities with portfolio fractions f ,...,f . Suppose the rate of
|     | 0   |     |     |     |     |     | 1 n |     |     |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
return on the riskless security is r and, to simplify the discussion, that this is also the
rateforborrowing,lending,andtheratepaidonshortsaleproceeds.LetC (s )be
ij
=
thematrixsuchthats ij ,i,j 1,...,n,isthecovarianceoftheithandjthsecurities
)T=
andM (m ,m ,...,m betherowvectorsuchthatm ,i 1,...,n,isthedrift
|     | = 1 | 2   | n   |     |     |     | i = |     |     |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
rateoftheithsecurity.Thentheportfoliosatisfies
| f 0 |       | f n  | 1,    |     |     |         |       |       |     |
| --- | ----- | ---- | ----- | --- | --- | ------- | ----- | ----- | --- |
|     | +···+ | =    |       |     |     |         |       |       |     |
| m   | f r   | f m  |       | f m | r   | f (m r) | f     | (m r) |     |
|     | 0     | 1    | 1     | n   | n   | 1 1     | n     | n     |     |
|     | =     | +    | +···+ |     | =   | + −     | +···+ | −     |     |
|     | r     | FT(M | R),   |     |     |         |       |       |     |
|     | = +   |      | −     |     |     |         |       |       |     |
s2 FTCF
(8.1)
=
|     | FT  |     |     | T   |     |     |     |     |     |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
where (f 1 ,...,f n ) and means “transpose”, and R is the column vector
(r,r,...,r)T=
oflengthn.
Thenourpreviousformulasandresultsforonesecurityplusarisklesssecurityapply
to g (f ,...,f ) m s2/2. This is a standard quadratic maximization problem.
|     | 1   | n = | −   |     |     |     |     |     |     |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
Using(8.1)andsolvingthesimultaneousequations∂g ∞ /∂f 0,i 1,...,n,weget
i
|     |     |     |     |     |     | ∞   | =   | =   |     |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
1
| F   | ∗ C −     | M   | R , |         |     |     |     |     |       |
| --- | --------- | --- | --- | ------- | --- | --- | --- | --- | ----- |
|     | =         | [ − | ]   |         |     |     |     |     |       |
| g   | (f ,...,f | )   | r   | (F )TCF | /2  |     |     |     | (8.2) |
|     | 1∗        | n∗  | = + | ∗       | ∗   |     |     |     |       |
∞
1
where for a unique solution we require C to exist, i.e., detC 0. When all the
|     |     |     |     |     |     | −   |     | (cid:15)= |     |
| --- | --- | --- | --- | --- | --- | --- | --- | --------- | --- |
securities are uncorrelated, C is diagonal and we have f (m r)/s or f
|     |                                         |     |     |     |     |     | i∗ i | ii  | i∗  |
| --- | --------------------------------------- | --- | --- | --- | --- | --- | ---- | --- | --- |
|     |                                         |     |     |     |     |     | =    | −   | =   |
| (m  | r)/s2,whichagreeswithEquation(7.3)whenn |     |     |     |     |     | 1.   |     |     |
| i − | i                                       |     |     |     |     |     | =    |     |     |

Ch.9: TheKellyCriterioninBlackjackSportsBetting,andtheStockMarket 419
Note:BRKissuedanewclassofcommon,tickersymbolBRK.B,withtheoldcom-
monchangingitssymboltoBRK.A.OneshareofBRK.Acanbeconvertedto30shares
ofBRK.Batanytime,butnotthereverse.BRK.Bhaslesservotingrightsandnoright
toassignaportionoftheannualquotaofcharitablecontributions.Bothweandthemar-
ket consider these differences insignificant and the A has consistently traded at about
30timesthepriceoftheB.
Ifthepriceratiowerealwaysexactly30to1andboththesesecuritieswereincluded
in an analysis, they would each have the same covariances with other securities, so
1doesnotexist.
| detC | 0andC | −   |     |     |     |     |     |     |     |
| ---- | ----- | --- | --- | --- | --- | --- | --- | --- | --- |
=
Ifthereisaninitialmarginconstraintofq, 0 (cid:2) q (cid:2) 1,thenwehavetheadditional
restriction
|     | f         | f   | (cid:2)1/q. |     |     |     |     |     | (8.3) |
| --- | --------- | --- | ----------- | --- | --- | --- | --- | --- | ----- |
|     | 1         |     | n           |     |     |     |     |     |       |
|     | | |+···+| |     | |           |     |     |     |     |     |       |
Then-dimensionalsubsetin(8.3)isclosedandbounded.
Iftherateforborrowingtofinancetheportfolioisr r e ,e (cid:3) 0,andtherate
|     |     |     |     |     |     | b   |     | b b |     |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
= +
paidontheshortsaleproceedsisr s r e s ,e s (cid:3) 0,thentheminEquation(8.1)is
= −
| altered.Letx |     | max(x,0)andx |     |     | max(0, | x)sox | x   | x forallx.Define |     |
| ------------ | --- | ------------ | --- | --- | ------ | ----- | --- | ---------------- | --- |
|              |     | +            |     | −   |        |       | +   | −                |     |
f f = f ,thefractionoftheportfolioheldlong.Letf = − = − f f ,
| +   | 1+      |     | n+  |     |     |     |     | − 1−    | n−  |
| --- | ------- | --- | --- | --- | --- | --- | --- | ------- | --- |
|     | = +···+ |     |     |     |     |     |     | = +···+ |     |
thefractionoftheportfolioheldshort.
| Case1.f |     | (cid:2)1 |     |     |     |     |     |     |     |
| ------- | --- | -------- | --- | --- | --- | --- | --- | --- | --- |
+
|         | m r | f (m | r)      | f   | (m r) | e f . |     |     | (8.4.1) |
| ------- | --- | ---- | ------- | --- | ----- | ----- | --- | --- | ------- |
|         |     | 1    | 1       | n   | n     | s −   |     |     |         |
|         | =   | +    | − +···+ |     | −     | −     |     |     |         |
| Case2.f |     | >1   |         |     |       |       |     |     |         |
+
|     | m r | f (m | r)        | f n | (m n r) | e b (f | 1)  | e s f . | (8.4.2) |
| --- | --- | ---- | --------- | --- | ------- | ------ | --- | ------- | ------- |
|     | =   | + 1  | 1 − +···+ |     | −       | − +    | − − | −       |         |
9. MyexperiencewiththeKellyapproach
How does the Kelly-optimal approach do in practice in the securities markets? In a
little-knownpaper(Thorp,1971)IdiscussedtheuseoftheKellycriterionforportfolio
management. Page 220 mentions that “On November 3, 1969, a private institutional
investor decided to ...use the Kelly criterion to allocate its assets”. This was actually
a private limited partnership, specializing in convertible hedging, which I managed.
A notable competitor at the time (see Institutional Investor (1998)) was future Nobel
prizewinnerHarryMarkowitz.After20months,ourrecordascitedwasagainof39.9%
versusagainfortheDowJonesIndustrialAverageof 4.2%.Markowitzdroppedout
+
after a couple of years, but we liked our results and persisted. What would the future
bring?
UptoMay1998,twentyeightandahalfyearssincetheinvestmentprogrambegan.
The partnership and its continuations have compounded at approximately 20% annu-
allywithastandarddeviationofabout6%andapproximatelyzerocorrelationwiththe
market (“market neutral”). Ten thousand dollars would, tax exempt, now be worth 18

420 E.O.Thorp
million dollars. To help persuade you that this may not be luck, I estimate that dur-
ing this period I have made about $80 billion worth of purchases and sales (“action”,
incasinolanguage)formyinvestors.Thisbreaksdownintosomethinglikeoneanda
quarter million individual “bets” averaging about $65,000 each, with on average hun-
dredsof“positions”inplaceatanyonetime.Overall,itwouldseemtobeamoderately
“longrun”withahighprobabilitythattheexcessperformanceismorethanchance.
10. Conclusion
Those individuals or institutions who are long term compounders should consider the
possibility of using the Kelly criterion to asymptotically maximize the expected com-
pound growth rate of their wealth. Investors with less tolerance for intermediate term
riskmayprefertousealesserfunction.Longtermcompoundersoughttoavoidusing
a greater fraction (“overbetting”). Therefore, to the extent that future probabilities are
uncertain,longtermcompoundersshouldfurtherlimittheirinvestmentfractionenough
topreventasignificantriskofoverbetting.
Acknowledgements
IthankDr.JerryBaesel,ProfessorSidBrowne,ProfessorPeterGriffin,Dr.ArtQuaife,
andDonSchlesingerforcommentsandcorrectionsandtoRichardReidforpostingthis
chapteronhiswebsite.IamalsoindebtedtoDr.ArtQuaifeforallowingmetousehis
analysisinthecasestudy.
This chapterhas beenrevisedand expandedsince its presentationat the10thInter-
nationalConferenceonGamblingandRiskTaking.
AppendixA. IntegralsforderivingmomentsofE ∞
I a2,b2 ∞ exp a2x2 b2/x2 dx,
0
=(cid:7) − +
(cid:14) (cid:15) 0 (cid:8) (cid:14) (cid:15)(cid:9)
I a2,b2 ∞ xnexp a2x2 b2/x2 dx.
n
=(cid:7) − +
(cid:14) (cid:15) 0 (cid:8) (cid:14) (cid:15)(cid:9)
GivenI findI
0 2
I a2,b2 ∞ exp a2x2 b2/x2 dx
0
=(cid:7) − +
(cid:14) (cid:15) 0 (cid:8) (cid:14) (cid:15)(cid:9)
0
exp a2/u2 b2u2 du/u2
=−(cid:7) − + −
(cid:8) (cid:14) (cid:15)(cid:9)(cid:14) (cid:15)
∞

Ch.9: TheKellyCriterioninBlackjackSportsBetting,andtheStockMarket 421
wherex 1/uanddx du/u2so
= =−
I a2,b2 ∞ x 2exp b2x2 a2/x2 I b2,a2 ,
0 − 2
(cid:14) (cid:15) =(cid:7) 0 (cid:8) − (cid:14) + (cid:15)(cid:9) = − (cid:14) (cid:15)
hence
√π
I a2,b2 I b2,a2 e 2ab,
2 0 − | |
− = = 2 b
(cid:14) (cid:15) (cid:14) (cid:15) | |
I ∞ exp a2x2 b2/x2 dx U V ∞ V dU (A.1)
0
=(cid:7) − + = · |
∞0
−(cid:7)
0 (cid:8) (cid:14) (cid:15)(cid:9) 0
whereU exp ,dV dx,dU (exp )( 2a2x 2b2x 3)andV x so
−
= [·] = = [·] − + =
I exp a2x2 b2/x2 x
0
= − + · |
∞0
(cid:8) (cid:14) (cid:15)(cid:9)
∞ 2a2x2 2b2/x2 exp a2x2 b2/x2 dx
−(cid:7) − + − +
0 (cid:14) (cid:15) (cid:8) (cid:14) (cid:15)(cid:9)
2a2I a2,b2 2b2I a2,b2 .
2 2
= − −
(cid:14) (cid:15) (cid:14) (cid:15)
Hence:
I a2,b2 2a2I a2,b2 2b2I a2,b2
0 2 2
= − −
(cid:14) (cid:15) (cid:14) (cid:15) (cid:14) (cid:15)
andI (a2,b2) I (b2,a2)sosubstitutingandsolvingforI gives
2 0 2
− =
1
I a2,b2 I a2,b2 2b2I b2,a2 .
2 = 2a2 0 + 0
(cid:14) (cid:15) (cid:22) (cid:14) (cid:15) (cid:14) (cid:15)(cid:23)
Comments.
(1) WecansolveforallevennbyusingI ,I andI ,andintegrationbyparts.
0 2 2
(2) WecanusetheindefiniteintegralJ corre − spondingtoI ,andthepreviousmethods,
0 0
tosolveforJ ,J ,andthenforallevenn.Since
2 2
−
√π
I a2,b2 e 2ab
0 − | |
= 2a
(cid:14) (cid:15) | |
then
√π
I a2,b2 e 2ab and
2 − | |
− = 2b
(cid:14) (cid:15) | |
1 √π √π √π
I a2,b2 2b2 e 2ab e 2ab 1/a 2b .
2 = 2a2 2a + 2b 7 − | | = 4a2 − | | | |+ | |
(cid:14) (cid:15) | | | | (cid:22) (cid:23)
AppendixB. Derivationofformula(3.1)
ThisisbasedonanotefromHowardTucker.Anyerrorsaremine.

422 E.O.Thorp
FromthepaperbyParanjapeandPark,ifx(t)isstandardBrownianmotion,ifa 0,
(cid:15)=
b>0,
P X(t)(cid:2)at b, 0(cid:2)t (cid:2)T X(T) s
+ | =
(cid:14) 2b (cid:15)
1 exp (aT B s) ifs (cid:2)aT b,
⎧ − −T + − 7 +
=⎨0
ifs >aT B.
+
Writethis⎩as:
P X(t)(cid:2)at b, 0(cid:2)t (cid:2)T X(T)
+ |
(cid:14) (cid:15)1
a.s.
1 exp 2b aT b X(T) ifX(T)(cid:2)aT b.
= − − + − T 7 +
(cid:14) (cid:15)
Takingexpectationsofbothsidesoftheabove,weget
P X(t)(cid:2)at b, 0(cid:2)t (cid:2)T
+
(cid:14) aT b (cid:15) 1
+ 1 e 2b(aT b s)1/T e s2/2T ds
− + − −
=(cid:7) − √2πT
(cid:14) (cid:15)
−∞
1 aT b e 2ab aT b
+ e s2/2T ds − + e (s 2b)2/2T ds.
− − −
= √2πT (cid:7) − √2πT (cid:7)
−∞ −∞
Hence
P(Xgoingabovelineat bduring 0,T ) 1 previousprobability
+ [ ] = −
1 1 aT b
∞ e s2/2T ds e 2ab − e u2/2T du,
− − −
= √2πT (cid:7)
aT b
+ · √2πT (cid:7)
+ −∞
whereu s 2b. (B.1)
= −
Now,whena 0,b>0,
=
2
P sup X(t)(cid:3)b ∞ e v2/2T dv,
40(cid:3)t(cid:3)T 5=;πT (cid:7) b −
whichagreeswithaknownformula(see,e.g.,p.261ofTucker(1967)).Inthecasea >
0,whenT ,since√T/T 0and√T s.d.ofX(T),thefirstintegral 0,
thesecondi → nteg ∞ ral 1,andP( → Xeverrisesab = ovelineat b) e 2ab.Similar → ly,in
−
→ + =
thecasea <0,P(everrisesabovelineat b) 1.
+ =
ThetheoremitcomesfromisduetoStenMalmquist,Oncertainconfidencecontours
for distribution functions, Ann. Math. Stat. 25 (1954), pp. 523–533. This theorem is
statedinS.R.ParanjapeandC.Park,Distributionofthesupremumofthetwo-parameter
Yeh–Wienerprocessontheboundary,J.Appl.Prob.10(1973).
Lettingα a√T,β b/√T,formula(B.1)becomes
= =
P() N( α β) e 2αβN(α β)whereα,β >0 or
−
· = − − + −

Ch.9: TheKellyCriterioninBlackjackSportsBetting,andtheStockMarket 423
P X(t)(cid:2)at b, 0(cid:2)t (cid:2)T 1 P() N(α β) e 2αβN(α β)
−
+ = − · = + − −
(cid:14) (cid:15)
fortheprobabilitythelineisneversurpassed.Thisfollowsfrom:
1 1
∞
e
s2/2T
ds
∞
e
x2/2dx
N( α β) and
− −
√2πT (cid:7) aT b = √2π (cid:7) a√T b/√T = − −
+ +
1 aT b
−
e
u2/2T
du N(α β)
−
√2πT (cid:7) = −
−∞
wheres aT b,x s/√T a√T b/√T,α a√T andβ b/√T.
= + = = + = =
Theformulabecomes:
P sup X(t) (at b) (cid:3)0: 0(cid:2)t (cid:2)T
− +
(cid:14)
N
(cid:8)
( α β) e
2(cid:9)abN(α
β)
(cid:15)
−
= − − + −
N( α β) e 2αβN(α β), α,β >0.
−
= − − + −
Observethat
P()<N( α β) N(α β) 1 N(α β) N(α β)
· − − + − = − + + −
α β (cid:22) (cid:23)
− ∞
α(x)dx α(x)dx <1
=(cid:7) +(cid:7)
α β
−∞ +
asitshouldbe.
AppendixC. Expectedtimetoreachgoal
Reference: Handbook of Mathematical Functions, Abramowitz and Stegun, Editors,
N.B.S.AppliedMath.Series55,June1964.
P.304,7.4.33giveswitherfz 2 z e t2 dt theintegral:
≡ √π 0 −
(cid:21)
exp a2x2 b2/x2 dx
(cid:7) − +
(cid:22) (cid:14) (cid:15)(cid:23)
√π
e2aberf(ax b/x) e 2aberf(ax b/x) C, a 0. (C.1)
−
= 4a + + − + (cid:15)=
(cid:8) (cid:9)
Nowtheleftsideis>0soforreala,werequirea >0otherwisetherightsideis<0,
acontradiction.
Wealsonotethatp.302,7.4.3.gives
1 π
∞ exp at2 b/t2 dt e 2√ab (C.2)
−
(cid:7) − + = 2;a
0 (cid:22) (cid:14) (cid:15)(cid:23)
with a >0, b>0.
ℜ ℜ

424 E.O.Thorp
Tocheck(C.2)v.(C.1),supposein(C.1)a >0,b>0andfindlim andlim
x 0 x
oferf(ax b/x)anderf(ax b/x), → →∞
+ −
lim(ax b/x) , lim(ax b/x) ,
x 0 + =+∞ x 0 − =−∞
↓ + ↓ +
lim (ax b/x) , lim (ax b/x) .
x + =+∞ x − =+∞
→∞ →∞
Equation(C.1)becomes
√π √π √π
e 2ab erf( ) erf( ) e 2ab2erf( ) e 2ab
− − −
4a ∞ − −∞ = 4a ∞ = 2a
(cid:8) (cid:9)
sinceweknowerf( ) 1.
In(C.2)replacea ∞ by = a2,bbyb2toget
1√π
I a2,b2 ∞ exp a2t2 b2/t2 dt e 2ab
0 − | |
≡(cid:7) − + = 2 a
(cid:14) (cid:15) 0 (cid:22) (cid:14) (cid:15)(cid:23) | |
whichisthesame.
Note:ifwechoosethelowerlimitofintegrationtobe0in(C.1),thenwecanfindC:
0+ √π
0 exp a2x2 b2/x2 dx e2aberf( ) e 2aberf( ) C
−
=(cid:7) − + = 4a ∞ + −∞ +
0 (cid:22) (cid:14) (cid:15)(cid:23) (cid:8) (cid:9)
√π
e2ab e 2ab C.
−
= 4a − +
(cid:8) (cid:9)
Whence
x
F(x) exp a2x2 b2/x2 dx
≡(cid:7) − +
0 (cid:22) (cid:14) (cid:15)(cid:23)
√π
e2ab erf(ax b/x) 1 e 2ab erf(ax b/x) 1 . (C.3)
−
= 4a + − + − +
(cid:22) (cid:8) (cid:9) (cid:8) (cid:9)(cid:23)
Toseehow(C.3)mighthavebeendiscovered,differentiate:
F (x) exp a2x2 b2/x2
′
= − +
√π(cid:22) (cid:14) (cid:15)(cid:23)
e2ab a b/x2 erf(ax b/x)
′
= 4a − +
(cid:22) (cid:14) (cid:15)
e 2ab a b/x2 erf(ax b/x) .
− ′
+ + −
(cid:14) (cid:15) (cid:23)
Nowerf(z) 2 exp( z2)so
′ = √π −
2 2
erf(ax b/x) exp (ax b/x)2 exp a2x2 b2/x2 2ab
′
+ = √π − + = √π − + +
(cid:8) (cid:9) (cid:22) (cid:14) (cid:15)(cid:23)
2
e 2abexp a2x2 b2/x2
−
= √π − +
(cid:22) (cid:14) (cid:15)(cid:23)

Ch.9: TheKellyCriterioninBlackjackSportsBetting,andtheStockMarket 425
and,settingb b,
←−
2
erf(ax b/x) e2abexp a2x2 b2/x2
′
− = √π − +
(cid:22) (cid:14) (cid:15)(cid:23)
whence
√π 2 2
F (x) a b/x2 a b/x2 exp a2x2 b2/x2
′
= 4a √π − + √π + 7 − +
(cid:14) (cid:15) (cid:14) (cid:15) (cid:22) (cid:14) (cid:15)(cid:23)
1
2a exp a2x2 b2/x2 exp a2x2 b2/x2 .
= 2a{ } − + = − +
(cid:22) (cid:14) (cid:15)(cid:23) (cid:22) (cid:14) (cid:15)(cid:23)
Caseofinterest:a <0,b>0.
Expect:
b>0, a (cid:2)0 F(T) 1asT ,
⇒ ↑ →∞
b>0, a >0 F(T) c<1asT .
⇒ ↑ →∞
Ifb>0,a 0:
=
F(T) N( β) N( β) 2N b/√T 2N(0) 1 asT .
= − + − = − ↑ = ↑∞
(cid:14) (cid:15)
Also,asexpectedF(T) 1asb 0.
↑ ↓
Ifb>0,a <0:Seebelow.
Ifb>0,a >0:
F(T) N a√T b/√T e 2abN a√T b/√T
−
= − − + −
N (cid:14) ( ) e 2abN( (cid:15) ) (cid:14) (cid:15)
−
→ −∞ + ∞
e 2ab <1 asT .
−
= ↑∞
Thisiscorrect.
Ifb 0:F(T) N( a√T ) N(a√T ) 1.Thisiscorrect.
= = − + =
LetF(T) P(X(t) (cid:3) at bforsomet,0 (cid:2) t (cid:2) T)whichequalsN( α β)
e 2abN(α = β)whereα a + √T andβ b/√T soab αβ;weassume − b > − 0an + d
−
− = = =
a <0inwhichcase0(cid:2)F(T)(cid:2)1andlim F(T) 1,lim F(T) 0;F isa
T T 0
probabilitydistributionfunction: →∞ = → =
lim F(T) N( ) e 2abN( ) 0,
−
T 0 = −∞ + −∞ =
→
lim F(T) N( ) e 2abN( ) 1.
−
T = +∞ + −∞ =
→∞
Thedensityfunctionis
∂ ∂
f(T) F (T) ( α β)N ( α β) e 2ab (α β)N (α β)
′ ′ − ′
= = ∂T − − − − + ∂T − −
where
∂α 1 ∂β 1
aT 1/2, bT 3/2,
− −
∂T = 2 ∂T =−2

426 E.O.Thorp
1 1 (a2T b2/T 2ab)
N ′ ( α β) e − (α + β)2/2 exp + + ,
− − = √2π = √2π − 2 7
1 1 (a2T b2/T 2ab)
N ′ (α β) e − (α − β)2/2 exp + − ,
− = √2π = √2π − 2 7
1 1 1 (a2T b2/T)
Tf(T) T aT − 1/2 bT − 3/2 e − abexp +
= (cid:5)−2 + 2 (cid:6)√2π − 2 7
1 1 1 (a2T b2/T)
Te − 2ab aT − 1/2 bT − 3/2 eabexp +
+ (cid:5)2 + 2 (cid:6)√2π − 2 7
e ab (a2T b2/T)
− ( aT + 1/2 bT − 1/2)exp +
= 2√2π(cid:12) − + − 2 7
(a2T b2/T)
aT + 1/2 bT − 1/2 exp +
+ + − 2 7(cid:13)
(cid:14) (cid:15)
be ab (a2T b2/T)
− T1/2exp − + .
= √2π 2 7
Theexpectedtimetothegoalis
be ab (a2T b2/T)
E ∞ Tf(T)dT − ∞ T − 1/2exp + dT,
∞ =(cid:7) 0 = √2π (cid:7) 0 − 2 7
T T1/2 x = 2 x ⎫ 2be − ab ∞ exp a 2 x2 b 2 x − 2 dx
dT
= 2xdx⎬= √2π (cid:7)
0
−(cid:12)(cid:5)√2(cid:6) +(cid:5)√2(cid:6) (cid:13)7
=
⎭ 2be ab a 2 b 2
−
I , .
0
= √2π (cid:5)(cid:5)√2(cid:6) (cid:5)√2(cid:6) (cid:6)
Now
√π
I a2,b2 e 2ab so
0 − | |
= 2a
(cid:14) (cid:15) | |
a 2 b 2 √π
I , e ab whence
0 −| |
(cid:5)(cid:5)√2(cid:6) (cid:5)√2(cid:6) (cid:6)= √2a
| |
2be ab √π b
E − e ab , a <0, b>0.
−| |
∞ = √2π √2a = a
| | | |
Note:
be ab (a2T b2/T)
f(T) F ′ (T) − T − 3/2exp − + >0
≡ = √2π 2 7
foralla,e.g.,a <0,soF(T)ismonotoneincreasing.Hence,sincelim F(T) 1
T
fora <0andlim F(T)<1fora >0,0(cid:2)F(T)(cid:2)1forallT so → w ∞ ehavem = ore
T
→∞

Ch.9: TheKellyCriterioninBlackjackSportsBetting,andtheStockMarket 427
| confidenceinusingtheformulafora |        |     |       |     | <0too. |      |     |     |
| ------------------------------- | ------ | --- | ----- | --- | ------ | ---- | --- | --- |
|                                 | Check: | E   | (a,b) | 0as |        | yes, |     |     |
|                                 |        |     |       | ↓   | ↓−∞    |      |     |     |
∞
|     |      | E   | (a,b) | asb   |     | yes,         |     |     |
| --- | ---- | --- | ----- | ----- | --- | ------------ | --- | --- |
|     |      |     | ∞     | ↑     | ↑   |              |     |     |
|     |      | E   | (a,b) | asa   |     | yes,         |     |     |
|     |      |     | ∞     | ↑ |   | |↓  |              |     |     |
|     | note | lim | E     | (a,b) |     | assuspected. |     |     |
=+∞
|     |     | a   | 0 + ∞ |     |     |     |     |     |
| --- | --- | --- | ----- | --- | --- | --- | --- | --- |
↓
This leads us to believe that in a fair coin toss (fair means no drift) and a gambler
withfinitecapital,theexpectedtimetoruinisinfinite.
This is correct. Feller gives D z(a z) as the duration of the game, where z is
|                                                |     |     |     |     | =   | −   |       |     |
| ---------------------------------------------- | --- | --- | --- | --- | --- | --- | ----- | --- |
| initialcapital,ruinisat0,andaisthegoal.Thenlim |     |     |     |     |     |     | D(a)  | .   |
|                                                |     |     |     |     |     |     | a =+∞ |     |
Note:E b/a meanstheexpectedtimeisthesameasthepointwhereaT →∞ b
|             | ∞   | =             | | | |     |     |     |     | +   |
| ----------- | --- | ------------- | --- | --- | --- | --- | --- | --- |
| crossesX(t) |     | 0.SeeFigure2. |     |     |     |     |     |     |
=
|     | E   | b/a , | a   | m/s2, | b   | lnλ, |     |     |
| --- | --- | ----- | --- | ----- | --- | ---- | --- | --- |
|     | =   | | |   | =−  |       |     | =    |     |     |
∞
|     | λ C/X |     | normalizedgoal, |     |     |     |     |     |
| --- | ----- | --- | --------------- | --- | --- | --- | --- | --- |
0
|     | =       | =   |     |       |     |       |     |     |
| --- | ------- | --- | --- | ----- | --- | ----- | --- | --- |
|     | m pln(1 |     | f)  | qln(1 | f)  | g(f), |     |     |
|     | =       | +   | +   | −     | ≡   |       |     |     |
2
|     | s2 pq          | ln (1            | f)/(1 |      | f) ,                |         |        |     |
| --- | -------------- | ---------------- | ----- | ---- | ------------------- | ------- | ------ | --- |
|     | =              |                  | +     | −    |                     |         |        |     |
|     | Kellyfractionf | (cid:22) (cid:8) |       | p q, | (cid:9)(cid:23) g(f | ) pln2p | qln2q, |     |
|     |                |                  | ∗     |      |                     | ∗       |        |     |
|     |                |                  | =     | −    |                     | =       | +      |     |
(lnλ)s2/g(f).
|     | Form>0, |     | E   |     |     |     |     |     |
| --- | ------- | --- | --- | --- | --- | --- | --- | --- |
=
∞
Nowthisistheexpectedtimeinvarianceunits.Howevers2
|     |     |     |     |     |     |     | varianceunits | 1trial |
| --- | --- | --- | --- | --- | --- | --- | ------------- | ------ |
=
so
|     |        | E    |        | lnλ | lnλ |     |     |     |
| --- | ------ | ---- | ------ | --- | --- | --- | --- | --- |
|     | n(λ,f) |      | ∞      |     |     |     |     |     |
|     |        | ≡ s2 | = g(f) | =   | m   |     |     |     |
istheexpectednumberoftrials.
|     | Check:                       | n(λ,f) |     | asλ | ,   |         |                         |     |
| --- | ---------------------------- | ------ | --- | --- | --- | ------- | ----------------------- | --- |
|     |                              |        | ↑   |     | ↑   |         |                         |     |
|     |                              | n(λ,f) |     | asλ |     | ,       |                         |     |
|     |                              |        | →∞  |     | →∞  |         |                         |     |
|     |                              | n(λ,f) |     | asm | 0,  |         |                         |     |
|     |                              |        | ↑   |     | ↓   |         |                         |     |
|     |                              | n(λ,f) |     | asm |     | 0.      |                         |     |
|     |                              |        | →∞  |     | →   |         |                         |     |
|     | Nowg(f)hasuniquemaximumatg(f |        |     |     |     | )wheref | p q,the“Kellyfraction”, |     |
|     |                              |        |     |     |     | ∗       | ∗                       |     |
= −
thereforen(λ,f)hasauniqueminimumforf f .Hencef reachesafixedgoalin
|     |     |     |     |     |     | =   | ∗ ∗ |     |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
leastexpectedtimeinthis,thecontinuouscase,sowemustbeasymptoticallycloseto
leastexpectedtimeinthediscretecase,whichthisapproximatesincreasingbywellin
thesenseoftheCLT(CentralLimitTheorem)anditsspecialcase,thenormalapprox-
imation to the binomial distribution. The difference here is the trials are asymmetric.
Thepositiveandnegativestepsizesareunequal.

428 E.O.Thorp
References
AssociatesFirstCapitalCorporation,1998.1997AnnualReport.AssociatesFirstCapitalCorporation,Dallas,
TX.
Black,F.,Scholes,M.,1973.Thepricingofoptionsandcorporateliabilities.JournalofPoliticalEconomy81,
637–659.
Breiman,L.,1961.Optimalgamblingsystemsforfavorablegames.In:FourthBerkeleySymposiumonProb-
abilityandStatistics,vol.I,pp.65–78.
Browne,S.,1996.ReachingGoalsbyaDeadline:Continuous-TimeActivePortfolioManagement.Columbia
University,NewYork.
Browne,S.,1997.Thereturnoninvestmentfromproportionalinvestmentstrategies.AdvancesinApplied
Probability30(1),216–238.
Buffett,M.,Clark,D.,1997.Buffettology.RawsonAssociates,SimonandSchuster,NewYork.
Cox,D.R.,Miller,H.D.,1965.TheTheoryofStochasticProcesses.Wiley,NewYork.
Feller,W.,1966.AnIntroductiontoProbabilityTheoryandItsApplications,vol.I,Revised.Wiley,New
York.
Griffin,P.A.,1979.TheTheoryofBlackjack.HuntingtonPress,LasVegas.Revised1995.
Hagstrom,R.G.Jr.,1994.TheWarrenBuffettWay.Wiley,NewYork.
Hagstrom,R.G.Jr.,2004.TheWarrenBuffettWay,seconded.Wiley,NewYork.
Hecht,R.,1995.Privatecorrespondence.
IbbotsonAssociates,1998.Yearbook:Stocks,Bonds,BillsandInflation(oranylateredition).IbbotsonAs-
sociates,Chicago.
InstitutionalInvestor,1998.IvoryTowerInvesting,pp.43–55(seep.44),March.
Kelly,J.L.,1956.Anewinterpretationofinformationrate.BellSystemTechnicalJournal35,917–926.
Kilpatrick,A.,1994.OfPermanentValue,theStoryofWarrenBuffet.DistributedbySouthernPublishers
Group,Birmingham,AL.
Kritzman,M.,1998.Riskandutility:basics.In:Bernstein,Damodaran(Eds.),InvestmentManagement.Wi-
ley,NewYork.Chapter2.
Lowenstein,R.,1995.TheMakingofanAmericanCapitalist.RandomHouse,NewYork.
Markowitz,H.,1959.PortfolioSelection.CowlesMonograph,vol.16.Wiley,NewYork.
McEnally,R.W.,1986.Latané’sbequest:thebestofportfoliostrategies.JournalofPortfolioManagement12
(2),21–30,Winter.
Quaife,A.,1995.UsingtheSharperatiotoevaluateinvestments.TheTransTimes4(1),February.Trans
TimeInc.,Oakland,CA.
Rotando, L.M., Thorp, E.O., 1992. The Kelly criterion and the stock market. American Mathematical
Monthly99,922–931,December.
Thorp,E.O.,1962.BeattheDealer.RandomHouse,NewYork.
Thorp,E.O.,1966.BeattheDealer,seconded.Vintage,NewYork.
Thorp,E.O.,1969.Optimalgamblingsystemsforfavorablegames.ReviewoftheInternationalStatistical
Institute37,273–293.
Thorp,E.O.,1971.PortfoliochoiceandtheKellycriterion.In:Proceedingsofthe1971BusinessandEco-
nomicsSectionoftheAmericanStatisticalAssociation,pp.215–224.
Thorp,E.O.,1984.TheMathematicsofGambling.LyleStuart,Secaucus,NJ.
Thorp,E.O.,Kassouf,S.T.,1967.BeattheMarket.RandomHouse,NewYork.
Thorp,E.O.,Walden,W.,1966.AwinningbetinNevadabaccarat,partI.JournaloftheAmericanStatistical
Association61,313–328.
Tucker,H.,1967.AGraduateCourseinProbability.AcademicPress,SanDiego,CA.
Wong,S.,1994.ProfessionalBlackjack.PiYeePress,LaJolla,CA.
