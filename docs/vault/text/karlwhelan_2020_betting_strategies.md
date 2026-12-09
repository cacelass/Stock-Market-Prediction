On Optimal Betting Strategies With
Multiple Mutually Exclusive Outcomes
Karl Whelan*
UniversityCollegeDublin
RevisedDraft
February2024
Abstract
Weexaminetheproblemofhowmuchrisk-averseagentswouldbewillingtobetoneventswhere
there are multiple possible winners but only one will actually win. We describe how this prob-
lem can be solved for concave utility functions and illustrate the properties of the solution. The
optimal betting strategy is more aggressive than strategies derived from considering each out-
come separately such as the Kelly criterion. The strategy also recommends sometimes placing
betswithnegativeexpectedreturnsbecausetheyactashedgesagainstlossesonotherbets. While
thisstrategymaximizesthebettor’ssubjectiveexpectedutility,ifbettingoddsincorporateaprofit
margin and reflect underlying probabilities correctly, then this more aggressive approach loses
moremoneyandresultsinlowerrealizedutility.
Keywords: Decision-makingunderuncertainty;optimalbetting;Kellycriterion
JELClassification: D81,G11
*karl.whelan@ucd.ie. ThankstoTadghHegartyforfeedbackonapreviousdraftandtotworefereesforconstructive
comments.

2
1. Introduction
You can bet on an event where there are multiple possible winners but only one will actually win.
Attheoddsoffered,yourassessmentoftheprobabilitiessuggeststheremaybemultiplebetsworth
taking. Howmuchdoyouplaceoneachbettomaximizeyourexpectedutility? Thisproblemapplies
togamblingonsportsorinvestinginpredictionmarketsbutitcanalsobegeneralizedtobusinessor
investmentopportunitieswherethemarketisperceivedashavingawinnertakesallproperty. This
paper shows how to solve the problem for concave utility functions, characterizes the properties of
the solution and describes how those who apply this solution would do if the probabilities implied
bytheoddsarecorrect.
Oneanswertoourquestionisprovidedbytheso-calledKellycriterion,derivedinafamous1956
paper by John L. Kelly, a Bell Labs scientist. The Kelly criterion provides a simple formula, based
on the odds and your subjective probability of the bet’s success, for how much to bet to maximize
your expected geometric average of wealth. While some have argued for the merits of maximizing
theexpectedgeometricaverageofwealthasanoptimallong-runinvestmentstrategy,thisapproach
canonlybeinterpretedasautility-maximizingstrategyifagentshavelogutility.1 Sincemostpeople
probablydonothavelogutility,PaulSamuelson(1971,1979)arguedvociferouslyagainstrecommen-
dationstousetheKellycriterion,includinghis1979papercontainingonlywordswithonesyllable.
Despite Samuelson’s efforts, the Kelly criterion is more influential than ever. Its popularity was
boosted by William’s Poundstone’s entertaining 2006 book Fortune’s Formula with its stories of at-
tempts by Claude Shannon, Edward Thorp and others to make money from Kelly’s rule at Vegas
roulette tables and investing in stock warrants. And in the modern world of online sports betting,
now legal in the United States since the abolition of its federal prohibition in 2018, the internet pro-
videsmany“Kellycalculators”illustratinghowmuchpeopleshouldbet.
An important limitation of the Kelly criterion—and its utility-maximizing equivalents that can
be derived under the assumption of non-log CRRA utility—is that it assumes there are only two
outcomes: Eitheraneventhappensoritdoesn’thappen. However,inmanycasestherearemultiple
possible outcomes but only one can occur. Someone who places two bets in December, one on the
ArsenaltowinthePremierLeagueandtheotheronManchesterCity,needstofactorinthatatmost
one of these bets will win. To correctly solve this problem, the optimal amount to place on each bet
needstobeafunctionoftheprobabilitiesofallN outcomesandofallN bettingodds. Weshowhow
toderivethissolutionandpresentitsimplications.
Tomyknowledge,onlyafewpiecesofacademicresearchhaveaddressedthisquestioninaprac-
ticalmanner. SmoczynskiandTomkins(2010)presentedasolutionmethodfortheproblemformax-
imizingtheexpectedlogofwealthandpresentedtwonumericalexamples. SungandJohnson(2010,
2012)describesolvingthisproblemforoptimizinglogutilityinthecontextofassessingwhetherthe
1See,forexampleMacLean,Thorp,ZhaoandZiemba(2011)

3
recommended strategy could potentially earn profits betting on UK horse racing but they do not
characterizethegeneralpropertiesoftheoptimalstrategy.
This paper adds the following new elements. First, we characterize optimal solutions for the
general case of concave utility, and present calculations for other CRRA utility functions as well
as log utility. We do this both for when there are two possible outcomes and for when there are N
possibleoutcomes. Forthetwooutcomecase,weshowthatwhileithasoftenbeenhypothesizedthat
optimal strategies for non-log CRRA utilities are well approximated by fractionally scaled versions
of the Kelly criterion with the coefficient of relative risk aversion as the scaling parameter, this is
generallyapoordescriptionofoptimalbettingbehavior.
Second, we explain the circumstances under which the optimal betting problem with multiple
mutually exclusive outcomes does and does not have a unique solution. We show that when book-
makers’ odds contain no profit margin and bettors can take both positive or negative positions—in
otherwords“laybets”areavailableaswellas“‘backbets”’—thereisnouniquesolutiontotheopti-
malbettingproblemwithN outcomes. Wethenexplainhowtheproblemhasasolutionwhenaprofit
marginforbookmakersisbuiltintooddsandwhenonlybetsbackingeventsoccurringcanbetaken.
Wesolvethemodelsusingstandardnumericalmethodsforconstrainedoptimizationproblemsand
thissolutionmethodworksforallconcaveutilityfunctions.
Third,weprovideamorecompletedescriptionofhowbettingbehaviordifferswhensolvingthe
true optimization problem relative to using the two-outcome rules implied by the Kelly criterion or
its non-log CRRA alternatives. At first glance, it may seem that factoring in that there is only one
winner would make betting less attractive than when using a two-outcome rule: The bets on both
ArsenalandCitymayseemabitlessprofitablerelativetocalculationsthatassumedbothcouldwin.
However,weshowthattheoptimalstrategyistobetmorethanrecommendedbytwo-outcomerules.
This is because the optimal strategy takes into account the value of bets as hedges against losses on
otherbets. Lossesononebetboostmarginalutilityinthestateoftheworldwhereanotherbetwins
andthisraisestheoptimalamountsplacedrelativetowhenonlythetwooutcomesofwin/don’twin
are considered. In particular, the true optimal strategy can involve placing bets that have negative
expectedreturns.
We use realistically calibrated simulation exercises to illustrate how much more aggressive the
optimal strategy is than two-outcome rules and to show the likely prevalence of taking negative
expected return bets. Sung and Johnson (2010) noted that negative expected return bets can be rec-
ommendedbytheoptimalrulebutthattheywereasmallfractionoftherecommendedbetsintheir
study and that their strategy did not suggest placing multiple bets on the same event. Our calcu-
lations suggests betting is much more aggressive under the optimal strategy than under the two-
outcomerules,thatmultiplebetsononeeventwouldbecommonifthisrulewasfollowedandthat
betswithnegativeexpectedreturnswouldalsobecommonlytaken.

4
Finally, we illustrate the performance of the derived betting strategy when the odds posted by
bookmakers are a correct reflection of the underlying probabilities. When applied by bettors who
mistakenly believe they have an edge over bookmakers, the more aggressive “optimal strategy”
resultsinlargerlossesandlowerutilitythaniftheyhadadoptedtwo-outcomeoptimalrules.
| 2. Optimal | Betting | With Two | Outcomes |     |     |
| ---------- | ------- | -------- | -------- | --- | --- |
We begin with a model with two possible outcomes. Bettors are offered a bet at a price p that will
return $1 if an event occurs and zero if it does not. They can also place a “lay bet” backing that the
event does not occur, which will cost 1 − p and pay out $1 if the event does not happen and zero
if it does. An agent with starting wealth w, utility function U (w) (with U(cid:48) > 0 and U(cid:48)(cid:48) < 0) and
subjectiveprobabilityπ thattheeventwilloccur,solvestheproblemofhowmanybetsxtoplaceby
maximizingtheirsubjectiveexpectedutility2
(cid:2) (cid:3)
|     |     | Max πU (w+x(1−p))+(1−π)U |     | (w−xp) | (1) |
| --- | --- | ------------------------ | --- | ------ | --- |
x
whereapositivexrepresentsabetthattheeventwillhappenandanegativexrepresentsabetthat
| theeventwillnothappen. |     | Thefirst-orderconditionis |     |     |     |
| ---------------------- | --- | ------------------------- | --- | --- | --- |
π(1−p)U(cid:48)(w+x(1−p)) (1−π)pU(cid:48)(w−xp)
= (2)
The marginal utility in the case of winning is monotonically falling in x and the marginal utility in
thecaseoflosingismonotonicallyrisinginx,soanyxthatsolvesthisequationwillbeunique. The
ratioofmarginalutilitiesis
|     |     | U(cid:48)(w+x(1−p)) | 1−π | p   |     |
| --- | --- | ------------------- | --- | --- | --- |
= (3)
|     |     | U(cid:48)(w−xp) | π   | 1−p |     |
| --- | --- | --------------- | --- | --- | --- |
whichmeansthatxdependspositivelyonπandnegativelyonp. Ifp = π,thenthemarginalutilities
| areequal,whichimpliesthatx |     | = 0,sonobetisplaced. |     |     |     |
| -------------------------- | --- | -------------------- | --- | --- | --- |
ForCRRAutility,

w1−σ−1
ifσ (cid:54)= 1,
1−σ
|     |     | U   | (w) =     |     | (4) |
| --- | --- | --- | --------- | --- | --- |
|     |     |     | logw ifσ | = 1 |     |
2Onecouldobjecttotheformulationofutilityasafunctionofwealth,sinceutilityisusuallymodeledasafunctionof
consumptionratherthanwealth.However,fortheCRRAutilityutilityfunctionsconsideredinthispaper,itiswellknown
thatwhensolvingoptimalconsumptionproblemswithdynamicprogramming,thevaluefunctionswithrespecttowealth
forthelifetimepresentdiscountvalueofutilitytakethesamefunctionalformastheoriginalconsumption-basedutility
function.Sothisutilityisbetterseenasameasureofthepresentdiscountedvalueoflifetimeutilityobtainedfromwealth
ratherthananinstantaneousflowofutilityfromwealth.

5
theoptimalbettingstrategyis
 (cid:16) (cid:17)1 
1− 1−π p σ
π 1−p
x =  w (5)
 (cid:16) (cid:17)1 
(1−p) 1−π p σ +p
π 1−p
Forlogutility,thenumberofbetsplacedis
(cid:18) (cid:19)
π−p
x = w (6)
p(1−p)
ThisisthefamousKellycriterionrule. Ifwerephrasethisintermsoffractionalbettingodds,sothat
you win O from a $1 bet if outcome one occurs, meaning O = 1 − 1, the total fraction of wealth
p
πO−(1−π)
allocatedonthebetispx = whichisthecommon“edgeoverodds”wayofexpressingthe
O
Kellycriterion,asusedforexamplebyPoundstone(2006).
Asexpected,thegrossamountsofbetsplaceddeclinesasthecoefficientofrelativeriskaversionσ
increasessoforbettorswithσ < 1,theiroptimalstrategyistobemoreaggressivethantheKellycri-
terionwhilethosewithσ > 1shouldbelessaggressive. InternetdiscussionsabouttheKellycriterion
commonlyfeaturetheconjecturethattherulecanbegeneralizedsothatthosewhohaveadifferent
tolerance for risk than log utility should use a “fractional Kelly” strategy, setting their investment
equaltotheKellycriterionamountdividedbyσ. However,whiletherearecertainconditionsunder
whichthisresultholds,itisnotanaccuratedescriptionoftheoptimalbettingproblem.3
Figure1showsratiosofthenumbersofbetsimpliedbyequation5tothecorrespondingnumber
of bets implied by the Kelly criterion in equation 6 for four different values of σ, for four different
valuesofπ andforasetofdecimalbettingsodds(O = 1)rangingfrom1(atwhichpointthebettors
p
take a negative position for each of the values of π and σ) up to 11 (at which point everyone takes
a positive position). If a fractional Kelly betting strategy with scaling factor σ−1 was the optimal
strategy then each of these lines would be flat and equal to σ−1. Instead the figure shows large and
systematicdeviationsfromthesevalues.
3SeeMaclean,ZiembaandLi(2005)foradiscussionoffractionalKellystrategieswheninvestinginassetsthatfollowa
Brownianmotion.

6
Figure1: Ratioofnumberofbetsinequation5tonumberimpliedtheKellycriterion(equation6)
forvariousodds,beliefs(π)andpreferencesσ

7
N
| 3. Betting | with |     | Outcomes: |     |     | A Non-Uniqueness |     |     |     |     | Result |     |     |
| ---------- | ---- | --- | --------- | --- | --- | ---------------- | --- | --- | --- | --- | ------ | --- | --- |
NowconsideramarketwhereaneventhasN possiblemutuallyexclusiveoutcomeswiththebook-
|     |     |     | p   |     |     |     |     | i   |     |     |     |     |     |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
maker offering prices i for bets that win $1 if outcome occurs and the bettor can take as many or
as few of the bets as they want. Those who rarely bet may imagine bettors don’t often take up the
opportunity to bet on multiple outcomes in the same event but I have been assured by a real-world
bookmakerthatitisquitecommon. Infact,therearemanywebsiteswith“dutching”calculatorsthat
tellyouhowmuchtoplaceoneachofanumberofoptionstoresultinthesameprofitshouldanyof
theoptionswin.4
For now, we will assume for now that the bookmaker does not take a profit so she sets each
price equal to her perceived probability of the outcome which means they expect both bettors and
| bookmakerstobreakevenoneachbet. |     |     |     |     |     | Thismeans |     |     |     |     |     |     |     |
| ------------------------------- | --- | --- | --- | --- | --- | --------- | --- | --- | --- | --- | --- | --- | --- |
N
(cid:88)
|     |     |     |     |     |     |     | p = | 1   |     |     |     |     | (7) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
i
i=1
For a bettor with a set of subjective beliefs π i about the probability of each outcome i, faced with
pricesp ,theexpectedutilitymaximizingstrategyisobtainedbysolving
i
|     |     |     |     |     |     | N        | (cid:32) |     | N        | (cid:33) |     |     |     |
| --- | --- | --- | --- | --- | --- | -------- | -------- | --- | -------- | -------- | --- | --- | --- |
|     |     |     |     |     |     | (cid:88) |          |     | (cid:88) |          |     |     |     |
|     |     |     |     | Max |     | π i      | U w+x    | i   | −        | x k p k  |     |     | (8) |
x1,x2,...,xN
|     |     |     |     |     |     | i=1 |     |     | k=1 |     |     |     |     |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
where again a positive x denotes a bet backing outcome i and a negative x is a bet that outcome i
|     |     |     | i   |     |     |     |     |     |     |     |     | i   |     |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
Thefirst-orderconditionfortheithbetis
willnotoccur.
|     |     |      |            | (cid:32) |     | N        | (cid:33) | N           |             | (cid:32) |     | N (cid:33) |     |
| --- | --- | ---- | ---------- | -------- | --- | -------- | -------- | ----------- | ----------- | -------- | --- | ---------- | --- |
|     |     |      |            |          |     | (cid:88) |          | (cid:88)    |             |          |     | (cid:88)   |     |
|     | π   | (1−p | )U(cid:48) | w+x      | −   | x p      | = p      |             | π U(cid:48) | w+x      | −   | x p        |     |
|     |     | i    | i          |          | i   | k        | k        | i           | n           |          | n   | k k        | (9) |
|     |     |      |            |          |     | k=1      |          | n(cid:54)=i |             |          |     | k=1        |     |
whichcanalsobewrittenas
|     |     |             | (cid:32) |     |          | (cid:33) |          |             | (cid:32) |     |          | (cid:33) |      |
| --- | --- | ----------- | -------- | --- | -------- | -------- | -------- | ----------- | -------- | --- | -------- | -------- | ---- |
|     |     |             |          |     | N        |          | N        |             |          |     | N        |          |      |
|     |     |             |          |     | (cid:88) |          | (cid:88) |             |          |     | (cid:88) |          |      |
|     |     | π U(cid:48) | w+x      | −   |          | x p =    | p        | π U(cid:48) | w+x      |     | −        | x p      | (10) |
|     |     | i           |          | i   |          | k k      | i        | n           |          | n   |          | k k      |      |
|     |     |             |          |     | k=1      |          | n=1      |             |          |     | k=1      |          |      |
Writingthemarginalutilitiesobtainedwhenoutcomeioccursas
|     |     |     |     |     |     | (cid:32) |     |     | (cid:33) |     |     |     |     |
| --- | --- | --- | --- | --- | --- | -------- | --- | --- | -------- | --- | --- | --- | --- |
N
(cid:88)
|     |     |     |     |     | U(cid:48) | = U(cid:48) w+x |     | −   | x p |     |     |     | (11) |
| --- | --- | --- | --- | --- | --------- | --------------- | --- | --- | --- | --- | --- | --- | ---- |
|     |     |     |     |     | i         |                 | i   |     | k k |     |     |     |      |
k=1
4Seeforexamplehttps://www.oddschecker.com/betting-tools/dutching-calculator
ThetermcomesfromthesupposedinventionofthistechniquebyDutchSchultz,whowas,amongotherthings,apparently
abelieverinsmoothingmarginalutilityacrossArrow-Debreustatesoftheworld.

8
anoptimalsetofbetsmustsatisfy
N
U(cid:48) = p i (cid:88) π U(cid:48) (12)
i π k k
i
k=1
Marginal utility when outcome i occurs rises with the price of the bet p and falls with the belief
i
π . This means any optimal solution will have the number of bets x varying positively with π and
i i i
negativelywithp , whichistobeexpected. Whatisperhapslessexpectedisthatthereisnounique
i
solutionfortheoptimalmarginalutilitiesandthusforthenumberofbetsx .
i
Thereasonforthisnon-uniquenessisasfollows. Let(x ,x ,...,x )beanoptimalsolution. This
1 2 N
meansthat(x +(cid:15),x +(cid:15),...,x +(cid:15))isalsoanoptimalsolutionbecause
1 2 N
(cid:32) N (cid:33) (cid:32) (cid:32) (cid:33) N (cid:33)
(cid:88) (cid:88) (cid:88)
U(cid:48) w+x +(cid:15)− (x +(cid:15))p = U(cid:48) w+x +(cid:15) 1− p − x p
i k k i k k k
k=1 k=1 k=1
(cid:32) N (cid:33)
(cid:88)
= U(cid:48) w+x − x p (13)
i k k
k=1
A more formal way to express the absence of a single optimum for this problem is to write the
first-orderconditionsinmatrixformas
AU(cid:48) = 0 (14)
where
   
(1−p )π −p π −p π ... −p π U(cid:48)
 1 1 1 2 1 3 1 N   1 
   
   
  −p 2 π 1 (1−p 2 )π 2 −p 2 π 3 ... −p 2 π N     U 2 (cid:48)  
   
A =    −p 3 π 1 −p 3 π 2 (1−p 3 )π 3 ... −p 3 π N    U(cid:48) =    U 3 (cid:48)    (15)
   
   
... ...
   
   
   
 ...   ... 
   
   
   
−p π −p π −p π ... (1−p )π U(cid:48)
N 1 N 2 N 3 N N N
Each of the columns of A sum to zero because
(cid:80)N
p = 1, so this matrix has rank N − 1. This
i=1 i
means there is an infinite number of combinations of marginal utilities that satisfy the optimality
conditions. Technically, the set of marginal utilities that solves this equation is defined by the null
(cid:16) (cid:17)
spaceofA,whichisallpossiblemultiplesof p1, p2,...., pN .
π1 π2 πN

9
One way to arrive at a unique optimal solution is to assume no bets are taken on one of the
contestant. This selects from the multiple possible solutions the only one that has the quantity of
bets on the excluded contestant being zero. Allowing only bets for or against one of the possible
outcomesiswhytherewasauniqueoptimalsolutioninthetwo-outcomecaseintheprevioussection.
But this idea of shutting down markets is just theoretical. In practice, bookmakers take bets on all
possible participants in sporting events and prediction markets allow people to take both positive
and negative positions on each available option, so we won’t consider this option when deriving a
solution.
| 4. Obtaining |     | A Unique | Solution |     |     |     |     |     |
| ------------ | --- | -------- | -------- | --- | --- | --- | --- | --- |
Two elements of real-world betting turn out to provide a unique optimal solution for our problem.
First, bookmakers have costs to cover and need to earn a profit to stay in business. This means the
pricesofthebetswillsumtomorethanone
N
(cid:88)
|     |     |     |     |     | p > 1 |     |     | (16) |
| --- | --- | --- | --- | --- | ----- | --- | --- | ---- |
i
i=1
The percentage to which these prices sum to greater than one is often termed the “overround” in
gambling circles and typical values in competitive betting markets tend to be around 4%. Second,
bookmakers do not typically take “lay” bets. Just because they offer a price of p on outcome i, that
i
|     |     |     |     | 1   | − p |     | i   |     |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
does not mean they are offering a price of i on outcome not occurring. So we will restrict
oursearchforanoptimalbettingstrategytopositivevaluesofx . Thebettor’sproblemcannowbe
i
expressedasaKarush-Kuhn-TuckerproblemwithLagrangian
|     |     |     |          | (cid:32) |                | (cid:33) |                          |      |
| --- | --- | --- | -------- | -------- | -------------- | -------- | ------------------------ | ---- |
|     |     |     |          | N        | N              |          |                          |      |
|     |     |     | (cid:88) |          | (cid:88)       |          |                          |      |
|     |     |     | L =      | π U w+x  | −              | x p +λ   | x                        | (17) |
|     |     |     |          | i        | i              | k k      | i i                      |      |
|     |     |     | i=1      |          | k=1            |          |                          |      |
|     |     |     |          |          | AU(cid:48) = λ | λ        | = (λ ,λ ,...,λ )(cid:48) |      |
The first-order conditions are now given by where 1 2 N , the constraints
x ≥ 0andλ ≥ 0andtheN complementaryslacknessconditionsλ x = 0.
| i   | i   |     |     |     |     |     | i i |     |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
Bothnewelementsoftheproblemarerequiredfortheretobeauniqueoptimalsolutionandthey
|     |     |     |     | (cid:80)N p | > 1 |     |     |     |
| --- | --- | --- | --- | ----------- | --- | --- | --- | --- |
interact with each other. The fact that i=1 i means there will be at least one binding non-
negativityconstraintforbettingquantities. Toseethis,notethatthestrategyoftakingoneofeachof
N betswillreturnadollarforsurebutwillalsobealoss-makingstrategysincethecostofthesebets
willbegreaterthanadollar. Soconsiderabettingstrategyforaneventwiththreepossibleoutcomes,
(x ,x ,x ) where all of the betting amounts are positive and x is the smallest of the number of
| 1 2 | 3   |     |     |     |     |     | 3           |     |
| --- | --- | --- | --- | --- | --- | --- | ----------- | --- |
|     |     |     |     |     |     |     | (x −x ,x −x | ,0) |
bets placed. This can be considered a combination of the betting strategy 1 3 2 3 and
(x ,x ,x ). Sincethelatterisforsurealosingstrategy,iftheoriginalstrategywasexpectedtomake
| 3 3 | 3   |     |     |     |     |     |     |     |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |

10
aprofit, thentheoptionofreducingeachbetsizebyx mustmakeagreaterprofitinallcases. This
3
meansthatifN −1ofthex arepositive,thentheNthmustbezerosothenon-negativityconstraint
i
willbebindingforatleastoneofthebets.
The sum of the prices no longer equaling one also means the previous argument for A having a
reduced rank no longer holds, so A is now an invertible matrix. But unless there are some binding
constraints,thefirst-orderconditionswouldjustreducetoAU(cid:48) 0whichonlyhassolutionU(cid:48)
|     |     |     |     |     | =   |     |     | = 0, |
| --- | --- | --- | --- | --- | --- | --- | --- | ---- |
which does not have a defined solution for any set of x s for concave utility functions. However,
i
| λ   |     | AU(cid:48) | = λ |     |     | N   |     |     |
| --- | --- | ---------- | --- | --- | --- | --- | --- | --- |
because at least one of the i are positive, has a unique solution for the state-contingent
marginalutilities.
)(cid:48)
Once we have a solution for the optimal marginal utilities θ = (θ ,θ ,...,θ , we can then map
|     |     |     |     |     | 1 2 | N   |     |     |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
x
these into i values for any concave utility function. For CRRA utility functions, this is done as
follows. Thesolutionstothefirst-orderconditionscanbewrittenas
|     |     | (cid:32) |     |     | (cid:33)−σ |     |     |     |
| --- | --- | -------- | --- | --- | ---------- | --- | --- | --- |
N
(cid:88)
| π (1−p | )   | w+x | −   | p x | = θ |     |     | (18) |
| ------ | --- | --- | --- | --- | --- | --- | --- | ---- |
| i      | i   |     | i   | k k | i   |     |     |      |
k=1
|     |     | (cid:18) |     |           |                    |          |     | (cid:19)(cid:48) |
| --- | --- | -------- | --- | --------- | ------------------ | -------- | --- | ---------------- |
|     |     | (cid:16) |     | (cid:17)1 | (cid:16) (cid:17)1 | (cid:16) |     | (cid:17)1        |
whichcanbere-writtenasAx = bwhereb = π1(1−p1) σ −w, π2(1−p2) σ −w,..., πN(1−pN) σ −w
.
|     |     |     | θ1  |     | θ2  |     | θN  |     |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
Thisproblemcanbesolvedforuniquenon-trivialvaluesofxbecauseAisinvertibleandb (cid:54)= 0.
Thisproblemhasbeenpreviouslydiscussedforthecaseofmaximizingtheexpectedlogofwealth
bySmoczynskiandTomkins(2010). Theyprovideanformulafortheamountofbetsthatshouldbe
placed among the sub-group of bets for which x > 0 is optimal, contingent on the other bets not
i
beingtaken. CallingthegroupofbetsthataretakenS andusingourterminology,theformulais
|     |     |     | (cid:0)(cid:80) |          | (cid:1) |     |     |      |
| --- | --- | --- | --------------- | -------- | ------- | --- | --- | ---- |
|     |     | π   |                 | π        |         |     |     |      |
|     |     | i   |                 | k∈/S k   |         |     |     |      |
|     | x i | =   | −               | (cid:80) |         |     |     | (19) |
|     |     | p   | 1−              | p        |         |     |     |      |
|     |     | i   |                 | k∈S      | k       |     |     |      |
whichcollapsestotheKellycriterionwhenonlyonebetisplaced. Thisformula, however, doesnot
determine which bets belong in S. Smoczynski and Tomkins show that for log utility, for x to be
i
positive,youneed
|     |     | π   | (cid:88) |     |     |     |     |     |
| --- | --- | --- | -------- | --- | --- | --- | --- | --- |
i
|     |     | >   | 1−  | p k x k |     |     |     | (20) |
| --- | --- | --- | --- | ------- | --- | --- | --- | ---- |
p
i
k∈S
πi
Theyrecommendaniterativealgorithmthatstartswiththebetwiththehighestvalueof andthen
pi
looks to add other bets, provided equation 20 is then satisfied for these bets, stopping with the first
betthatdoesnotsatisfythiscondition.
Incontrast,weusetheMatlabfunctionfmincon,whichemploysaninteriorpointalgorithm,to
solvetheLagrangianoptimizationprobleminequation17foranyconcaveutilityfunction.5 Matlab
5SeeWright(1992)foradiscussionofinteriorpointalgorithms.

11
programs available on my website show that for log utility, this code provides the same answers
as the two numerical examples in Smoczynski and Tomkins (2010) and, more generally, that the
solutionsforbettingamountswithlogutilitysatisfyequation19. Thecodesolvesthemodelquickly
forallpossibleCRRAutilityfunctionsaswellasotherconcavefunctionssuchasexponentialutility
functions. Italsoallowsforeasycomputationoftheoptimalbettingstrategyacrossawiderangeof
environments.
5. Illustration with a Simple Example
We first illustrate the properties of the optimal solutions with a simple example, comparing them
withthedecisionsderivedfromatwo-outcomeapproach. Assumethatthebettor’ssubjectiveprob-
abilities are π = π = π = 1 and prices for bets are set as a markup over the market’s assessment
1 2 3 3
of the underlying probabilities. These probabilities could be either the subjective assessment of a
bookmaker in the case of fixed-odds betting or the probabilities implied by the public’s beliefs in
pari-mutuelbettingodds. Forsimplicity,wewillrefertotheseasbookmaker’sprobabilities. Wewill
assume a constant markup across bets so that prices sum to 1 , meaning the bookmaker believes
0.96
eachbetwillhaveanaveragelossrateforbettorsof4%.
We assume p = 1 1, so the bettor views it has having expected loss rate of 4%. The other
2 0.963
pricesarebasedonarangeofbookmakerprobabilitiesforthefirstbetthatgofromπ = 1/3−0.2to
1
π = 1/3+0.2whiletherangeforthethirdbetgoesfromπ = 1/3+0.2toπ = 1/3−0.2. Thismeans
1 3 1
that,fromtheperspectiveofthebettor,thefirstbetgoesfromhavinganexpectedprofitof40%toan
expected loss of 40% with the third bet having the opposite pattern as p increases. Figure 2 shows
1
thefractionofwealthputatriskbytheoptimalbettingstrategyforthisrangeofpricesforlogutility
and compares it with the recommended optimal strategy when considering only two outcomes, in
thiscasetheKellycriterion,thistimewiththerestrictionx ≥ 0imposed.
i
Relative to the Kelly criterion with a non-negativity constraint, there are two key differences.
First,theoptimalstrategyrecommendslargeramountsbeplacedonthebetsperceivedasprofitable.
For the two cases at the extremes of the graphs, the optimal strategy recommends betting about 8
percent more than recommended by the Kelly criterion. Second, and more strikingly, the optimal
strategyrecommendsbettingonthesecondoutcome—whichhasafixedexpectedlossrateof4%—
when p is not close to its true value and and for the amount placed on this bet increases as betting
1
positionsontheotheroptionsrise. Forthemostextremegapsbetweenpricesandbeliefsconsidered
here, the optimal strategy recommends betting about 50 percent more money as a than the Kelly
criterion.
Figure 3 shows how the the optimal strategy generates higher expected utility than the Kelly
criterion. While the two strategies give almost equal utilities when the prices are not too different

12
frombeliefs,attheextremesthedifferencesarelarger: Forthelargestdifferencesbetweenbeliefsand
prices shown here and for starting wealth of w = 1, the optimal strategy gives an expected log of
post-bettingwealthof0.134whiletheKellycriterionbetsgiveavalueof0.121.
It may seem counter-intuitive for any optimal strategy to involve placing a bet that you believe
will, on average, lose money but these agents are not maximizing their expected return but rather
expectedutility. Bettorsdecidehowmuchtobetbasedonthemarginalutilitytheywillobtainifthe
bet wins. In the example in Figure 2, as the amounts staked on the first and third bets increase, the
bettorknowsthatifoutcome2occurs,theywillhavelosttheirlargebetoneither1or3. Diminishing
marginalutilitymeansthatthemarginalutilityfromtakingthesecondbetishigherandso,inmany
cases,itisdeemedworthtakingdespiteitspricebeinghigherthanthebettor’ssubjectivebeliefabout
its probability of success. The negative expected value bet on outcome 2 works as a hedge against
thelossofutilitywhenthepreferredbetloses.
While expected arithmetic mean returns play no role in the decisions of someone with concave
utility,forthelogutilityfunctionusedhere,itisthegeometricmeanofwealththatmatters. Consider,
for example, the case where p = 1.04(1/3−0.2) and w = 1. In this case, the optimal set of bets is
1
(x ,x ,x ) = (1.76,0.32,0). Thisgeneratesanexpectedgeometricmeanofwealthforourbettorof
1 2 3
µg = (2.40) 1 3 (0.96) 1 3 (0.65) 1 3 = 1.143 (21)
where the three numbers in the calculation are wealth when outcome 1 happens, when outcome 2
happens and when outcome 3 happens. You might think the bettor will be better off cutting out
their negative expected value bets on the second option and just betting (x ,x ,x ) = (1.76,0,0).
1 2 3
However,thegeometricmeanofwealthinthiscaseis
µg = (2.51)3 1 (0.76) 1 3 (0.76) 1 3 = 1.128. (22)
which is lower than for the optimal betting strategy. Not taking the second bet boosted the return
in the case of the first and third outcomes but reduced it when the second outcome occurs and this
lattereffectdominates.
Figures 4 and 5 repeat the same calculations for σ = 2 (more risk averse than log utility) and
σ = 0.5 (less risk averse). In both figures, we compare the optimal betting strategy to the two-
outcome optimal strategy given by equation 5 rather than the Kelly criterion, which is not optimal
forthesebettorsunderanycircumstances. Whilethescaleofbettingishigherforσ = 0.5andlower
forσ = 2,thesamepatternsareevident. Relativetotherecommendationofequation5,theoptimal
strategy calls for more betting and all agents are willing to take the negative expected value bet on
thesecondoutcomeoncep hasdepartedsufficientlyfromone-third.
1

13
Figure2: Optimalfractionofwealthplacedonbetsforσ = 1comparedwithtwo-outcome
recommendationsasp goesfrom0.139to0.555,whilep goesfrom0.555to0.139andp = 0.347.
1 3 2

14
Figure3: Logofwealthforoptimalbetsforσ = 1comparedwithtwo-outcomerecommendationsas
p goesfrom0.139to0.555,whilep goesfrom0.555to0.139andp = 0.347.
1 3 2

15
Figure4: Optimalfractionofwealthplacedonbetsforσ = 2comparedwithtwo-outcome
recommendationsasp goesfrom0.139to0.555,whilep goesfrom0.555to0.139andp = 0.347.
1 3 2

16
Figure5: Optimalfractionofwealthplacedonbetsσ = 0.5comparedwithtwo-outcome
recommendationsasp goesfrom0.139to0.555,whilep goesfrom0.555to0.139andp = 0.347.
1 3 2

17
6. A More Realistic Simulation Exercise
Thepreviousstylizedexamplegivessomeintuitionfortheoptimalbettingstrategybutherewewill
provideamorerealisticsimulationmodeltogiveasenseofhowmuchmoreaggressivetheoptimal
strategy is than the two-outcome rule, the extent to which bets with negative expected returns will
betakenandhowthesewillvarywiththemagnitudesofthegapsbetweenbettor’sbeliefsandthose
impliedbytheodds.
The only previous study that examines a closely related question is Sung and Johnson’s paper
on using the generalized optimal rule for betting on UK horse racing. In light of the well-known
pattern of favorite-longshot bias in horse racing such that bets on favorites tend to lose less than
bets on longshots, they use a logit model to map the odds into better measures of the underlying
probabilities. Theythenusetheseprobabilityestimatestomaximizeequation8forlogutilitysubject
tobetshavingtobepositive. Acrossthe1,910racesonwhichtheyassessthisstrategy,theyreportthe
optimalstrategyrecommendedplacing565betson492races,sotheirmethodmainlyrecommended
notbettingandrarelyproposedtakingmultiplebetsonthesamerace. Also,whileSungandJohnson
notedthatbetswithanegativeexpectedreturnweresometimesrecommended,fewoccurredintheir
exercise and they conclude “the Kelly wagering strategy ensures that, in general, only those horses
forwhichthepredictedprobabilityofwinningexceedstheoddsimpliedprobabilityarebet”.
Thesefindings,however,arelikelytobespecifictoSungandJohnson’smethodwhichgenerally
producedestimatedprobabilitiesthatwereclosetothoseimpliedbythebookmaker’sodds. Butthe
fact that sporting events generally attract bettors on all the available options suggests it is common
forbettorstohavebeliefsthatdiffersufficientlyfromtheprobabilitiesimpliedbytheoddsforthem
to be willing to take a bet. Here, we show that for even modest levels of disagreement between a
bettor’ssubjectiveprobabilitiesandthoseimpliedbytheodds,thegeneralizedoptimalityconditions
recommend a much larger scale of betting than when only two outcomes are considered. They also
commonlyrecommendtakingonmultiplebetsandregularlyprescribetakingonbetswithanegative
expectedreturn.
Wesimulateaneventwith5possibleoutcomes. Pricesaresetasamarkuponasetofbookmaker’s
estimatedprobabilitiesoftheithoutcomeoccurring
p = µπ i = 1,...,5 (23)
i i
whereagainwesetµ = 1 . Foreachsimulation,fourofthefiveeventswerepickedatrandomand
0.96
thebookmaker’sprobabilitiessetas
π = 0.2+(cid:15) (24)
i i
where (cid:15) ∼ N (0,γ). We have used γ = 0.02 in the simulations reported here. The fifth probability
i
wasthensettomakethebookmaker’sprobabilitiessumtoone. Ifthesumofthefirstfourrandomly

18
chosen probabilities was over 1, the final probability was set to a small number just above zero and
theremainingprobabilitieswerere-scaledsoallprobabilitiessummedtoone. Thiscalibrationmeans
theaverageeventisperceivedbythebookmakersashavingfiveequallylikelywinnersbutthereare
variations such that the smallest win probability in large simulations tends to be about 0.05 and the
largesttobeabout0.35. However,thevalueofγ doesnotmatterfortheresultsthatwepresenthere.
This has been introduced for realism rather than its use in illustrating the properties of the optimal
strategy.
Thebeliefsofbettorsarethenmodeledasfollows. Beliefsaboutfouroftheoutcomesareselected
atrandomandsetas
π˜ = π +η (25)
i i i
whereη ∼ N (0,θ)andthesametechniqueasbeforeisusedtoruleoutnegativesubjectiveprobabil-
i
itiesandensuretheseprobabilitiessumtoone. Thisspecificationmeansthatthebettorsonaverage
havethesamebeliefsasthebookmakerbutdifferaccordingtotherandomlydrawnη series(atthis
i
point, no judgment is being made on which of the parties are more likely to be correct). Figure 6
illustrates a typical pattern of bookmaker and bettor beliefs generated by the values θ = γ = 0.02
withascatterplotof50,000beliefsandprobabilitiesfromasimulationwith10,000runs.
Table 1 summarizes the optimal betting strategy for different preferences for risk and for differ-
ing values of θ, illustrating the size of the bettor’s typical disagreement with the bookmaker. The
reportedfiguresareeachaveragedover10,000repetitions. Theupperpanelshowshowmuchmore
betting the optimal strategy recommends. For θ = 0.01, the optimal strategy recommends about
one-thirdmorebettingthanthetwo-outcomerulesbutthisrisesrapidlyasθ increases. Forθ = 0.03
and σ = 2, the optimal rule recommends almost two and a half times as much betting as the two-
outcomerule. Themiddlepanelshowsthatsomeofthislargerbettingcomesfromplacingbetsthat
have negative expected value. For θ = 0.01, these constitute about 10 percent of all bets, rising to
about17percentforθ = 0.02andabout21percentforθ = 0.03. Finally,thebottompanelshowsthat
placingmultiplebetsiscommon,withtwobetsmorecommonthanonewhenθ = 0.01andθ = 0.03
implyinganaverageofthreebetsfromthefiveoptions.
Figure7illustratestheoptimalbettingstrategyfrom100,000simulationsforlogutilitybyplotting
a scatter plot of the fraction of wealth placed at risk for each individual bet and against the bettor’s
subjective expected return from placing $1 on these bets, which is π˜ −p . It does this for both for
i i
the optimal strategy (left panel) and for the Kelly criterion (right panel). The figure illustrates how
theoptimalstrategyismoreaggressivebothinbettingmorewhenbetshavepositiveexpectedvalue
but also in placing often quite large fractions of wealth on bets with negative expected returns. In
fact,thelargestabsolutebettingpositionsareforbetswithexpectedreturnsthatareeitherjustabove
orbelowzero. Inspectionofthesecasesshowstheyoccurwhenlargeamountshavebeenplacedon
multiple other outcomes. The “twin peaks” pattern in the graph stems from large positions on low

19
ornegativeprofitabilitybetsbeingoptimalwhenotherbigbetshavebeenplaced.
Figure6: Simulatedprobabilitybeliefsofbookmakersandbettorswithγ = θ = 0.02and10,000
repetitions

20
Table1: Characteristicsoftheoptimalbettingstrategywithw = 1andγ = 0.02forthreevaluesofθ
(standarddeviationofdifferencebetweenbettors’beliefsandtrueprobabilities)andthreevaluesof
σ.
10,000repetitions.
Ratiooftotalamountsatriskrelativetothetwo-outcomerule
| θ = 0.01     | θ = 0.02 | θ = 0.03 |
| ------------ | -------- | -------- |
| σ = 0.5 1.29 | 1.7      | 1.86     |
σ = 1
| 1.33       | 1.86 | 2.19 |
| ---------- | ---- | ---- |
| σ = 2 1.33 | 1.95 | 2.44 |
Fractionofbetswithnegativeexpectedreturns
| θ = 0.01      | θ = 0.02 | θ = 0.03 |
| ------------- | -------- | -------- |
| σ = 0.5 0.102 | 0.169    | 0.209    |
| σ = 1 0.119   | 0.175    | 0.212    |
| σ = 2 0.139   | 0.185    | 0.218    |
Averagenumberofbetsplaced
| θ = 0.01     | θ = 0.02 | θ = 0.03 |
| ------------ | -------- | -------- |
| σ = 0.5 1.65 | 2.6      | 3.04     |
σ = 1
| 1.73       | 2.65 | 3.03 |
| ---------- | ---- | ---- |
| σ = 2 1.83 | 2.68 | 3.11 |

21
Figure7: Expectedreturnsandfractionsofwealthatriskforlogutilityforbothoptimalstrategy
andtheKellycriterion. γ = θ = 0.02and100,000repetitions.

22
7. Implications When Odds Reflect Probabilities
The optimal strategy presented here may be of use to a certain type of person. That person would
have to be smart enough to be better than bookmakers at figuring out the probabilities for certain
eventsbutnotsosmartthattheyalreadyknowhowtousethisinformationtooptimisetheirutility.
OnemightquestionwhethersuchpeopleexistbuttheconsiderabledemandforonlineKellycriterion
calculatorssuggestmanypeopleconsiderthemselvestobethiskindofperson.
There is another explanation for this demand which is that there are many people who believe
they are better than bookmakers at calculating probabilities but are actually not. Consider betting
markets on sports, which have been widely examined by academic research. As noted above, these
markets tend not to be perfectly efficient and tend to exhibit a favorite-longshot bias. This has been
extensivelydocumentedforpari-mutuelbettingmarkets,assummarizedbySnowbergandWolfers
(2008),butthispatternhasalsobeenfoundforfixed-oddsbettingmarketswherebookmakerssetthe
odds.6 However, these inefficiencies relate to some people systematically losing more than others,
nottosomestrategiesmakingprofits.
Infact,thereisnobodyofevidencethatanyreliablesystemavailabletothegeneralpublicexists
to systematically make profits betting on sports. I say “available to the general public” because
there are some well-known professional gamblers who appear to consistently make profits. The
mostfamous, Tony“theLizard”Bloom, runsthesecretivefirmStarLizardwhichtakesmoneyfrom
millionaires to place bets on sports based on complex statistical algorithms. StarLizard places its
betsinAsianmarketswhichdonotdeducttaxfromwinningsandhavelowbookmaker’smargins.7
ReportssuggestthatStarLizardlooktomakeaverageprofitmarginsof1%to3%ontheirbets.8 Thus,
it seems likely that Bloom’s edge over bookmakers is pretty small. And most people searching the
internetforKellycalculatorsarenotlikeTonyBloom,sotheirchancesofhavinganedgearelikelyto
beverysmall.
To illustrate what happens when bettors do not actually have an edge over bookmakers, we
describehowthedifferentstrategiesinthesimulationsjustreportedwillperformifthebookmaker’s
probabilities are correct. We report outcomes for the subjective optimal strategy, the two-outcome
rule and a benchmark rule of randomly betting 3% of wealth. Table 2 reports these results for log
utility. It shows that as the beliefs of bettors become less accurate (meaning θ rises), losses increase
forthetwo-outcomerulebutriseevenmoreforouraggressive“optimal”strategy. Withθ = 0.01,so
beliefsarerelativelyaccurate,lossesasafractionofwealthareworsefortheoptimalstrategybutstill
relativelysmall. However,asasimplemetricforhowbadlythisstrategyperformswhenθ = 0.03,a
6See,forexample,Cain,LawandPeel(2003). TwomorerecentstudiesdocumentingthispatternareMoscowitzand
Vasudevan(2022)forbettingonUSbasketballandfootballgamesandHegartyandWhelan(2023)forbettingonEuropean
soccer.
7Whelan(2023)describeshowfederalincometaxationofgamblingwinningsmakesitessentiallyimpossibleforanyone
toconsistentlymakeapost-taxprofitbettingonsportsintheUS.
8SeethisstorybyBusinessInsiderhttps://www.thejournal.ie/tony-bloom-starlizard-2597458-Feb2016/

23
weekly set of bets placed by someone adopting this strategy will see them lose 26% of their wealth
afterayear.
Thesehigherlossesarenotbecausethemoreaggressivebettorspickparticularlybadbets. None
of these bettors have either particularly good or bad insights and the average loss rates across their
bets all equal 4% due to the bookmaker’s margin, so total losses are driven by how much money is
putatrisk. Withθ = 0.03,thelog-utilitybettorisplacing14.7%oftheirwealthatrisk,comparedwith
the 6.7% recommended by the Kelly criterion. For reference, the strategy of using 3% of wealth to
placebetsrandomlywillloseabout6%overthecourseofayearwiththisvalueofthebookmaker’s
margin.
Tables3and4repeatthesecalculationsforCRRAcoefficientsσ = 2andσ = 0.5,againcomparing
theoptimalstrategywiththestrategyrecommendedbyequation5ratherthantheKellycriterion. As
expected, losses from all strategies are lower for the more risk-averse bettor with σ = 2 and higher
for the less risk-averse bettor with σ = 0.5. In the worst case scenario of a bettor with σ = 0.5 and
with inaccurate beliefs such than θ = 0.03, expected losses over the course of a year of weekly bets
wouldbe40%ofwealth. Wedon’treportrealizedutilitiesinthetablesbuttheseutilitiesarealways
lowerforoptimalstrategyformaximizingsubjectiveexpectedutilitythanforthetwo-outcomerules.
Table2: Lossimplicationsforbettingstrategieswithlogutility,w = 1andγ = 0.02forthreevalues
ofθ (standarddeviationofdifferencebetweenbettors’beliefsandtrueprobabilities)forthe
five-outcomecase. 10,000repetitions.
θ = 0.01 θ = 0.02 θ = 0.03
Averagepercentofwealthlostforoptimalstrategy 0.060% 0.280% 0.590%
Averagepercentofwealthlostfortwooutcomerule 0.046% 0.150% 0.270%
Averagepercentofwealthatriskforoptimalstrategy 1.51% 7.11% 14.66%
Averagepercentatriskfortwooutcomerule 1.14% 3.80% 6.73%
Expectedwealthafter52betswiththeoptimalstrategy 0.969 0.862 0.737
Expectedwealthafter52betswiththetwo-outcomestrategy 0.976 0.924 0.869
Averagelossfromrandomlybetting3%ofwealth 0.12%
Expectedwealthafter52betsrandomlybetting3%ofwealth 0.939

24
Table3: LossimplicationsforbettingstrategieswithCRRAcoefficientσ = 2,w = 1andγ = 0.02for
threevaluesofθ(standarddeviationofdifferencebetweenbettors’beliefsandtrueprobabilities)for
thefive-outcomecase. 10,000repetitions.
θ = 0.01 θ = 0.02 θ = 0.03
Averagepercentofwealthlostforoptimalstrategy 0.030% 0.147% 0.319%
Averagepercentofwealthlostfortwooutcomestrategy 0.022% 0.074% 0.129%
Averagepercentofwealthatriskforoptimalstrategy 0.75% 3.67% 7.98%
Averagepercentatriskfortwooutcomestrategy 0.56% 1.86% 3.2%
Expectedwealthafter52betswiththeoptimalstrategy 0.984 0.926 0.847
Expectedwealthafter52betswiththetwo-outcomestrategy 0.978 0.934 0.935
Table4: LossimplicationsforbettingstrategieswithCRRAcoefficientσ = 0.5,w = 1andγ = 0.02
forthreevaluesofθ(standarddeviationofdifferencebetweenbettors’beliefsandtrueprobabilities)
forthefive-outcomecase. 10,000repetitions.
θ = 0.01 θ = 0.02 θ = 0.03
Averagepercentofwealthlostforoptimalstrategy 0.120% 0.539% 0.976%
Averagepercentofwealthlostfortwooutcomestrategy 0.093% 0.320% 0.571%
Averagepercentofwealthatriskforoptimalstrategy 3.03% 13.47% 24.42%
Averagepercentatriskfortwooutcomestrategy 2.34% 8.01% 14.26%
Expectedwealthafter52betswiththeoptimalstrategy 0.939 0.755 0.600
Expectedwealthafter52betswiththetwo-outcomestrategy 0.952 0.846 0.743

25
8. Conclusions
Opportunities to bet on contests where only one of multiple bets can win are common. Beyond the
obvious examples in sports betting, it is also possible to bet on events such as which politician will
winanelectionorwhichmoviewillwintheOscarforbestpicture. Wehaveshownhowtosolvethe
general problem of how much to bet for people with concave utility when market prices include a
bookmaker’smarginanditisnotpossibleto“short”anyoftheoptions.
Our analysis can be thought of as either a piece of positive economics, in that it is a description
of how people will behave if they are maximizing subjective expected utility given a specific set of
beliefs,orasaprescriptivesetofrecommendations.
If thought of as the former, we have shown that subjective expected utility maximizers with
beliefs that differ from the probabilities implied by the bookmakers odds will be more aggressive
whenbettingoneventswithmultiplemutuallyexclusivewinnersthantheywouldbewhenbetting
on events with two possible outcomes. One prediction that emerges from this interpretation is that
data on how people bet on different sports should show them wagering larger average amounts as
the number of options they are offered increases. For many years, it was not possible to obtain any
dataonbettingvolumesbutresearchersareincreasinglyworkingwithbookmakerstoanalyzetheir
data(forexample,Flepp,NueschandFrank,2016andOtting,Deutscher,SingletonandDeAngelis,
2022)soitmaybepossibletotestthisideawiththedataavailabletothesebusinesses.
However,thealternativewaytothinkoftheseresults—andonethatismoreinkeepingwiththe
literature on the Kelly criterion—is that they explain optimal strategies to people who are perhaps
unaware of the best approach to take. And indeed, among the plethora of online Kelly criterion
calculators, there is one that allows you to plug in probabilities and odds for multiple mutually
exclusiveoutcomesthatproducesrecommendationsthatarethesameasthosederivedhere.9 Inthe
hypothetical casewhere bettorshave a superiorunderstanding ofthe probabilities tothose who set
theodds,thisoptimalstrategycanbeusedtogeneratehigherutility.
It is important to stress, however, that under the more likely scenario in which a bettor does
not have superior insight into the underlying probabilities, the strategies derived here will result in
greater losses than from considering just two outcomes. In praising the Kelly criterion, MacLean
et al (2011) concluded that “In addition to maximizing the asymptotic rate of long-term growth of
capital, it avoids bankruptcy and overwhelms any essentially different investment strategy in the
long run.” However, they also noted (page 97) in relation to calculating the means and variances
that go into the Kelly criterion calculation “What’s clear is that getting means correctly estimated
is crucial for portfolio success.” This is true for the Kelly criterion and it is even more true for the
strategiesderivedhere. Caveatemptor.
9At the time of writing, you can find at this link https://www.sportsbookreview.com/betting-calculators/kelly-
calculator/Therearealsosomesitesthatinaccuratelydescribehowtodothesecalculations.

26
References
[1] Cain, Michael, David Law, David Peel (2003). “The Favourite-Longshot Bias, Bookmaker Mar-
ginsandInsiderTradinginaVarietyofBettingMarkets,”BulletinofEconomicResearch,Volume
55,pages263-273.
[2] Flepp, Raphael, StephanNueschandEgonFranck(2016).“DoesBettorSentimentAffectBook-
makerPricing?” JournalofSportsEconomics,Volume17,pages3-11.
[3] Hegarty,TadghandKarlWhelan(2023).ForecastingSoccerMatchesWithBettingOdds: ATale
ofTwoMarkets,CEPRDiscussionPaperNo.17949.
[4] Kelly, John L. (1956). “A New Interpretation of Information Rate.” Bell System Technical Journal,
Volume35,pages917–926.
[5] Maclean, Leonard, William T. Ziemba and Yuming Li (2005). “Time to Wealth Goals in Capital
Accumulation,”QuantitativeFinance,Volume5,pages343–355.
[6] Maclean, Leonard, Edward Thorp, Yonggan Zhao and William Ziemba (2011). “How Does the
Fortune’sFormulaKellyCapitalGrowthModelPerform?” JournalofPortfolioManagement,Vol-
ume37,pages96-111.
[7] Moscowitz,TobiasandKaushikVasudevan(2022).BettingwithoutBeta.YaleUniversityWork-
ingpaper.
[8] Otting, Marius, Christian Deutscher, Carl Singleton and Luca De Angelis (2022). Gambling on
Momentum.UniversityofReadingEconomicsDiscussionPaperNo.2022-10.
[9] Poundstone, William (2006). Fortune’s Formula: The Untold Story of the Scientific Betting System
ThatBeattheCasinosandWallStreet,Hill&Wang.
[10] Samuelson,Paul(1971).“TheFallacyofMaximizingtheGeometricMeaninLongSequencesof
Investing or Gambling,” Proceedings of the National Academy of Sciences, Volume 68, pages
2493-2496.
[11] Samuelson, Paul (1979). “Why We Should Not Make Mean Log of Wealth Big Though Years to
ActAreLong,”JournalofBankingandFinance,Volume3,pages305-307.
[12] Smoczynski, PeterandDaveTomkins(2010).“AnExplicitSolutiontotheProblemofOptimiz-
ingtheAllocationsofaBettor’sWealthWhenWageringonHorseRaces”,MathematicalScientist,
Volume35,pages10-17.
[13] Snowberg,ErikandJustinWolfers,(2008).ExaminingExplanationsofaMarketAnomaly: Pref-
erencesorPerceptions? inHandbookofSportsandLotteryMarkets,pages103–136.Elsevier.

27
[14] Sung,Ming-ChienandJohnnieJohnson(2010).“RevealingWeak-FormInefficiencyinaMarket
for State Contingent Claims: The Importance of Market Ecology, Modelling Procedures and
InvestmentStrategies,”Economica,Volume305,pages128-147.
[15] Sung,Ming-ChienandJohnnieJohnson(2012).“DiscoveringaProfitableStrategyinanAppar-
entlyEfficientMarket: ExploitingtheActionsofLessInformedTradersinSpeculativeMarkets,”
JournalofBusinessFinanceandAccounting,Volume39,pages1131-1159.
[16] Whelan,Karl(2023).“USTaxationofGamblingWinningsandIncentivestoBet,”JournalofGam-
blingStudies,Volume39,pages1253–1271.
[17] Wright,Margaret(1992).“InteriorMethodsforConstrainedOptimization,”ActaNumerica,Vol-
ume1,pages341–407
