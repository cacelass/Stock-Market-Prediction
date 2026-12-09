1202
luJ
51
]MP.nif-q[
1v72880.7012:viXra
Optimal sports betting strategies in practice:
an experimental review
Matej Uhr´ın, Gustav Sˇourek, Ondrˇej Huba´cˇek, Filip Zˇelezny´
Department of Computer Science
Czech Technical University in Prague
Abstract
We investigate the most popular approaches to the problem of sports betting investment based on
modern portfolio theory and the Kelly criterion. We define the problem setting, the formal investment
strategies, and review their common modifications used in practice. The underlying purpose of the
reviewed modifications is to mitigate the additional risk stemming from the unrealistic mathematical
assumptions of the formal strategies. We test the resulting methods using a unified evaluation protocol
for three sports: horse racing, basketball and soccer. The results show the practical necessity of the
additional risk-control methods and demonstrate their individual benefits. Particularly, an adaptive
variantofthepopular“fractionalKelly”methodisaverysuitablechoiceacrossawiderangeofsettings.
sports betting, betting strategies, risk management, bankrollmanagement
1 Introduction
Sports betting systems generally consist of two essential components – (i) predictive models, generating
probabilistic estimates for the given match outcomes, and (ii) bankroll management strategies, optimizing
the expected progressionof wealth in time. In this work, we focus solely on the latter.
While muchofthe availableresearchonbetting systems is centredaroundthe predictive modelling part,
often completely neglecting the need for betting portfolio optimization, we show that, given a predictive
model, the betting strategy has a major influence on the final measures of profit. Consequently, a worse
model with a better strategy can easily outperform a better model with a worse strategy.
Lackingadeeperunderstandingoftheinvestmentpartoftheproblem,practitionersoftenresorttotrivial
practices such as various forms of flat betting. We show that these are inferior to the formal strategies, not
just theoretically but also from a practical perspective. There are two basic streams of research in the
formal approaches, stemming from information theory and economics, respectively. The first, and the most
widespread, is the Kelly criterion (Kelly Jr, 1956), also known as the geometric mean policy, maximizing
the expected long-term growth of wealth. The second is the approach of Markowitz’s Modern portfolio
theory (Markowitz, 1952), balancing the criteria of expected profit and profit variance as a measure of risk.
Whilemathematicallysound,theformalstrategiesarebasedonunrealisticassumptions. Themostlimit-
ingassumptionintheirapplicationtosportsbettingistheknowledgeoftrueprobabilitiesofindividualmatch
outcomes. Other complications of the problem include the multiplicity of outcomes and parallel matches.
Weinvestigatetheexistingmodificationsoftheformalstrategiesproposedtoaddresstheproblemsoccurring
in practice and evaluate them experimentally in 3 different sports domains - horse racing, basketball, and
football.
The paper is structured as follows. In Section 2 we define the concept of a betting strategy and the
dimensions of the underlying optimization problem. In Section 3 we review the related work touching
differentfacets ofriskand bankrollmanagementin betting. InSection4 we formally introduce the twocore
strategies of Kelly and Markowitz. The modifications of the core strategies proposed to manage the extra
riskoccurringinpracticearethenintroducedinSection5. Finally,weexperimentallyevaluatethestrategies
in practical scenarios in Section 6 and conclude the paper in Section 7.
1

| 2   | Problem |     | Definition |     |     |     |     |     |     |     |     |     |
| --- | ------- | --- | ---------- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
In its core, sports betting is a simple stochastic game where the player p repeatedly allocates a distribution
|     |     |     |     |     |     |     |     |     |     | R   | N   |     |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
of fractions (f i ∈ [0,1], f i ≤ 1) of her current bankroll W ∈ at time t ∈ over possible stochastic
i
results r ∈ R of a matchP, coming from a distribution P (r ) over the domain R of the random variable R,
|     | i   |     |     |     |     |     |     | r   | i   |     |     |     |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
describing allthe possible outcomes of the givenmatch attime step t. Eachofthe possible match outcomes
R
r i is then associated with so-called odds (o i ∈ ≥1 ) by the bookmaker b : r i 7→ o i . Should a particular
outcome i be realized (R = r ), a payoff o ·f ·W from the associated odds and fraction is to be received
|     |     |     |     | i   |     | i   | i   |     |     |     |     |     |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
by the player p. In the opposite case, the player loses the allocated portion f i ·W of her bankroll to the
bookmaker b. Each of the particular betting outcomes r is thus binary1 in nature, and the potential net
i
| profit | w   | from allocation | on  | the | i-th outcome |     | is thus |     |     |     |     |     |
| ------ | --- | --------------- | --- | --- | ------------ | --- | ------- | --- | --- | --- | --- | --- |
i
|        |     |             | o i ·f      | i ·W | −f i | ·W  | with | prob. P   | r (r i ) | (if R=r    | i is realized) |       |
| ------ | --- | ----------- | ----------- | ---- | ---- | --- | ---- | --------- | -------- | ---------- | -------------- | ----- |
|        |     | w =         |             |      |      |     |      |           |          |            |                | (2.1) |
|        |     | i           | (cid:26) −f | ·W   |      |     | with | prob. 1−P | (r       | ) (if R6=r | )              |       |
|        |     |             |             | i    |      |     |      |           | r        | i          | i              |       |
| giving | an  | expectation |             |      |      |     |      |           |          |            |                |       |
E
Pr [w i ]=P r (r i )·(o i f i W −f i W)+(1−P r (r i ))·(−f i W) (2.2)
Clearly, the profits of the bettor and bookmaker are directly opposite and, assuming a closed system of
bettors and bookmakers, this is a zero-sum game. The goal of both the player p and the bookmaker b is
to maximize their long-term profits W t→∞ as measured by their respective utilities (Section 4). Given the
stochasticnatureofthegame,thenaturaldesideratumoftheplayeristoallocatethefractionsf =f ,...,f
1 n
| so  | as to target | a high | total | expectation |     | of profit | W          |            |     |        |     |       |
| --- | ------------ | ------ | ----- | ----------- | --- | --------- | ---------- | ---------- | --- | ------ | --- | ----- |
|     |              |        |       |             | E   | [W]=E     |            | w          | =   | E [w ] |     | (2.3) |
|     |              |        |       |             | Pr  |           | Pr(cid:20) | i (cid:21) |     | Pr i   |     |       |
|     |              |        |       |             |     |           |            | Xi         | Xi  |        |     |       |
Note that, in this work, we assume the two players to take on the asymmetric roles of market maker b
and market taker p, where the bookmaker b always starts by laying out the odds o = [o ,...,o n ] for the
1
possible match results r = [r ,...,r ] first, consequently to which the player p reacts with his best policy
|     |     |     |     | 1   | n   |     |     |     |     |     |     |     |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
for allocation p : r i 7→ f i of her current wealth W t . In contrast to e.g. the, less common, betting exchange
setting, in this work we assume solely the strategies for the role of the market taker p, which is the most
| common | setup   | for bettors |     | in practice. |     |     |     |     |     |     |     |     |
| ------ | ------- | ----------- | --- | ------------ | --- | --- | --- | --- | --- | --- | --- | --- |
| 2.1    | Betting | Strategy    |     |              |     |     |     |     |     |     |     |     |
Aplayer’sbettingstrategyforagamewithnoutcomesisafunctiongmappingasetofprobabilisticestimates
pˆ = pˆ,...,pˆ and bookmaker’s odds o = o ,...,o onto a set of fractions f = f ,...,f of the current
|        | i   | n           |      |     |      |          | 1            | n         |     |     | 1 n |       |
| ------ | --- | ----------- | ---- | --- | ---- | -------- | ------------ | --------- | --- | --- | --- | ----- |
| wealth | W   | to be waged | over | the | game | outcomes | r            | =r ,...,r |     |     |     |       |
|        |     | t           |      |     |      |          |              | 1         | n   |     |     |       |
|        |     |             |      |     |      |          | g :(pˆ,o)7→f |           |     |     |     | (2.4) |
Typically, the estimated distribution vector pˆ comes from a probabilistic model P of the player and is
p
Pˆ,
similar to, yet most likely different from, the (unknown) true probability distribution P = P 6= P
p r p r
(Section 2.3). The vector of the waged fractions f is then often referred to as the portfolio over individual
| “assets” | i   | (Section      | 4.2)    |     |        |     |           |          |          |     |     |       |
| -------- | --- | ------------- | ------- | --- | ------ | --- | --------- | -------- | -------- | --- | --- | ----- |
|          |     |               |         |     |        |     | f =       | f ,...,f |          |     |     | (2.5) |
|          |     |               |         |     |        |     |           | 1        | n        |     |     |       |
|          |     |               |         |     |        |     | (cid:2)   |          | (cid:3)  |     |     |       |
| where    | f i | indicates the | portion | of  | wealth | W t | allocated | to i-th  | outcome. |     |     |       |
1Notethisconcernsanindividualr andnot|R|,i.e. amatchcanhavemanypossibleoutcomesr i,buteachr hasabinary
|     |     |     |     |     | i   |     |     |     |     |     | i   |     |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
realization,resultingexclusivelyineitherwinorlossofthebetassociatedwithit.
2

| 2.2 Fixed | Odds |     |     |     |     |     |     |     |     |
| --------- | ---- | --- | --- | --- | --- | --- | --- | --- | --- |
Wefurtherassumeaso-calledfixed-oddsbettingsetupwhich,asopposedtoe.g. parimutuelsetting(Hausch et al.,
2008),alwaysoffersknownoddsdistributionoinadvanceofthegamefortheplayer’sstrategyg tocalculate
with. Inits mostbasic form, we candemonstratethe givensetting ona simple coin-tossinggameas follows.
Example 2.1 Assume a fair coin-tossing game with two, equally probable, outcomes R={Heads,Tails}
|     |     |     |     | 0.5 | for | the coin | falling | r =Heads |     |
| --- | --- | --- | --- | --- | --- | -------- | ------- | -------- | --- |
1
|     |     | P   | r (r i )= |              |     |          |         |            | (2.6) |
| --- | --- | --- | --------- | ------------ | --- | -------- | ------- | ---------- | ----- |
|     |     |     |           | (cid:26) 0.5 | for | the coin | falling | r 2 =Tails |       |
r i∈R
| The odds | by the bookmaker | b     | could    | then be  | set up | e.g.     | as follows |            |       |
| -------- | ---------------- | ----- | -------- | -------- | ------ | -------- | ---------- | ---------- | ----- |
|          |                  |       |          | o 1 =1.9 | for    | the coin | falling    | r 1 =Heads |       |
|          |                  | b(r i | )=       |          |        |          |            |            | (2.7) |
|          |                  |       | (cid:26) | o =1.9   | for    | the coin | falling    | r =Tails   |       |
|          |                  | ri∈   | R        | 2        |        |          |            | 2          |       |
$1,
Let the bettor allocate a fixed wager, such as on the r 1 = Heads. She then receives an extra w 1 =
(1.9−1)∗1 profit if the associatedoutcome r =Heads is realized,or losses the placedwager$1 otherwise.
1
It is easy to see that this particular game is generally disadvantageous for the bettor, and there exist no
strategy for her to make long-term profits, since the expected profit for each outcome of the game is simply
negative:
E[w ]=E[w
|     |     |     | 1   | 2 ]=0.5·1.9·1+0.5·(−1)=−0.05 |     |     |     |     | (2.8) |
| --- | --- | --- | --- | ---------------------------- | --- | --- | --- | --- | ----- |
Thisfollowsdirectlyfromthefactthattheoddsareunbiased andsubfair. Thismeansthatthedistributionof
1
their inversevalues P b :r i 7→ is proportionalto the true probabilitydistributionoverthe game outcomes,
oi
but it does not form a probability distribution as the values do not sum up to 1:
|     |     |     |     |     |       | 1   | 1     |     |       |
| --- | --- | --- | --- | --- | ----- | --- | ----- | --- | ----- |
|     |     |     |     | P   | (r )= | +   | ≈1.05 |     | (2.9) |
b i
|     |     |     |     | Xi  |     | o 1 | o 2 |     |     |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
Outofthethreesettings(Cover and Thomas,2012): fair, subfair,superfair,thesubfair oddsaretypically
theonlysettingforabookmakertobeabletogenerateprofits. Wewillfurtherlimitourselvestothissetting
| as it is the | only valid setup | working | in  | practice. | The | value | of  |     |     |
| ------------ | ---------------- | ------- | --- | --------- | --- | ----- | --- | --- | --- |
K
1 −1
|     |     |     |     |         |     | j=1 | oj  |     |        |
| --- | --- | --- | --- | ------- | --- | --- | --- | --- | ------ |
|     |     |     |     | margin= |     |     |     |     | (2.10) |
|     |     |     |     |         |     | P   | K 1 |     |        |
j=1
oj
P
is thencalledthe bookmaker’smargin2 (alsoknownas“vigorish”,“houseedge”,“cut”etc.),andrepresents
the negative expected value of the game given the probabilities P b implied from the odds are unbiased
estimates of the true outcome probabilities P . Note that this is a typical game setting operated in the
r
gamblingindustry,suchasinvariouscasinogames,wherethereisnospaceforlong-termprofitablestrategies.
| However,   | we note that | the situation |     | in sports | betting | is  | principally | different. |     |
| ---------- | ------------ | ------------- | --- | --------- | ------- | --- | ----------- | ---------- | --- |
| 2.3 Biased | Estimates    |               |     |           |         |     |             |            |     |
InExample2.1withafaircoin,boththebookmakerandbettorknewthetrueoutcomeprobabilitydistribu-
tion (i.e. P r (r 1 =H)=0.5; P r (r 2 =T)=0.5). This setting is very elegantfrom mathematical perspective,
since one can calculate exact expected values of profits and consequently derive optimal betting strategies
(Section 4). Such mathematically optimal strategies can be theoretically applied in artificial environments
with handcrafted generators of randomness (e.g. the casinos). However, in the context of sports betting,
andotherpracticalsettingssuchasstockmarketinvesting,this isgenerallyimpossible. Inthis experimental
review, we thus focus on the scenarios, where the probability estimates of both the bookmaker P b and the
playerP are biased w.r.t. the realoutcome probability distribution P . Let us consideran extension of the
| p   |     |     |     |     |     |     |     | r   |     |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
coin-tossing game from Example 2.1 to demonstrate properties of such a setting.
| 2Oftenwronglycalculatedassimplytheremainderover1asPK |     |     |     |     |     |     | 1 −1  |     |     |
| ---------------------------------------------------- | --- | --- | --- | --- | --- | --- | ----- | --- | --- |
|                                                      |     |     |     |     |     |     | j=1 o |     |     |
j
3

|     |     |     |     |     |      | P r    |      |     |     |     |     |
| --- | --- | --- | --- | --- | ---- | ------ | ---- | --- | --- | --- | --- |
|     |     |     |     |     | [p   | ,...,p | ]    |     |     |     |     |
|     |     |     |     |     |      | r1     | rn D |     |     |     |     |
|     |     |     |     |     | Pb | |        | |P   |     |     |     |     |
|     |     |     |     |     | ,    |        |      | r,P |     |     |     |
|     |     |     |     | D|  | Pr   |        |      |     |     |     |     |
p|
|     |     |     | P         |      |     |        |     | P         |      |     |     |
| --- | --- | --- | --------- | ---- | --- | ------ | --- | --------- | ---- | --- | --- |
|     |     |     |           | b    |     |        |     | p         |      |     |     |
|     |     |     | [p ,...,p |      |     |        |     | [p ,...,p |      |     |     |
|     |     |     | b1        | bn ] |     | D|P ,P | |   | p1        | pn ] |     |     |
|     |     |     |           |      |     | b      | p   |           |      |     |     |
Figure 1: A typicalsports betting setting for a game with n outcomes,displaying bookmaker’sprobabilistic
estimates P and player’s estimates P , both distanced from the true distribution P and from each other.
|     | b   |     |     | p   |     |     |     |     |     | r   |     |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
Example 2.2 Consider a biased coin-tossing game where the coin bias is unknown to both the bookmaker
| and the | player. Let | us set-up | the | bias such | that    |     |       |     |     |     |        |
| ------- | ----------- | --------- | --- | --------- | ------- | --- | ----- | --- | --- | --- | ------ |
|         |             |           |     |           |         | 0.6 | for r | =H  |     |     |        |
|         |             |           |     |           | P (r )= |     | 1     |     |     |     | (2.11) |
r i
|     |     |     |     |     | (cid:26) | 0.4 | for r 2 | =T  |     |     |     |
| --- | --- | --- | --- | --- | -------- | --- | ------- | --- | --- | --- | --- |
r i∈R
Let us further assume that the player p has a probabilistic model of the game, producing biased estimates
=Pˆ
P p r as
|     |     |     |     |     |              | 0.55 | for r | =H  |     |     |        |
| --- | --- | --- | --- | --- | ------------ | ---- | ----- | --- | --- | --- | ------ |
|     |     |     |     | P   | (r )=        |      | 1     |     |     |     | (2.12) |
|     |     |     |     |     | p i          | 0.45 | for r | =T  |     |     |        |
|     |     |     |     |     | i∈R (cid:26) |      | 2     |     |     |     |        |
r
Pˆ,P
Finally, assume the bookmaker is also biased with his estimates P = 6= P , according to which he
|         |                       |          |      |         |              |          |                  | b r | b   | p        |        |
| ------- | --------------------- | -------- | ---- | ------- | ------------ | -------- | ---------------- | --- | --- | -------- | ------ |
| sets up | the odds distribution |          | o,   | lowered | by a margin3 | m=0.05   |                  |     |     |          |        |
|         |                       |          | 0.65 | for r   | =H           |          | 1 ·(1−0.05)≈1.46 |     |     | for r =H |        |
|         |                       |          |      | 1       |              |          |                  |     |     | 1        |        |
|         | P b (r                | i )=     |      |         | b(r i        | )=       | 0.65             |     |     |          | (2.13) |
|         |                       | (cid:26) | 0.35 | for r   | =T           | (cid:26) | 1 ·(1−0.05)≈2.71 |     |     | for r =T |        |
|         | r i∈R                 |          |      | 2       | ri∈          | R        | 0. 35            |     |     | 2        |        |
Note thatwhile the odds are stillsubfair, the bookmaker’sbias w.r.t. P now createsspace for exploitation,
r
| since the | true expected | values | are  | no longer | purely   | negative.  |     |         |     |     |        |
| --------- | ------------- | ------ | ---- | --------- | -------- | ---------- | --- | ------- | --- | --- | ------ |
|           |               | E      | [w ] | = P       | (r )·b(r | )−1≈−0.124 |     | for R=r | =H  |     |        |
|           |               |        | Pr 1 | r         | 1 1      |            |     |         | 1   |     | (2.14) |
|           |               | E      | [w ] | = P       | (r )·b(r | )−1≈0.084  |     | for R=r | =T  |     |        |
|           |               |        | Pr 2 | r         | 2 2      |            |     |         | 2   |     |        |
i.e. thepuntercouldmakelong-termprofitsifbettingappropriateamountsonther =T outcome. However,
2
not knowing the true probabilities P , the player’s calculation of expected values will now be biased, too
r
|     |     |     |     | E [w  | ] = P | (r )·b(r   | )−1≈−0.197 |     |     |     |        |
| --- | --- | --- | --- | ----- | ----- | ---------- | ---------- | --- | --- | --- | ------ |
|     |     |     |     | Pp    | 1     | p 1        | 1          |     |     |     |        |
|     |     |     |     | E     |       |            |            |     |     |     | (2.15) |
|     |     |     |     | Pp [w | ] = P | p (r )·b(r | )−1≈0.22   |     |     |     |        |
|     |     |     |     |       | 2     | 2          | 2          |     |     |     |        |
nevertheless, despite the expected values calculated by the punter w.r.t. her P estimate being wrong, in
p
this particular setting, she correctly identified the positive expected value in the r 2 =T outcome and could
theoretically make a profit with an appropriate strategy modification (Section 5).
′
Generally, P = Pˆ and P = Pˆ are going to be somewhat biased w.r.t. P as well as w.r.t. each
|     | p   | r   | b   | r   |     |     |     |     |     | r   |     |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
other (i.e. P p 6= P b , as long as the player does not simply copy from the bookmaker). The individual
biases can be captured by statistical measures, such as the KullbackLeibler, or better yet JensenShannon,
divergences (Cover and Thomas, 2012), and the probabilistic setting of each game for a particular match
canthenbe understoodasatripletofprobabilitydistributionsoverthe outcomes,asdepictedinFigure2.3.
3Inpractice,thedistributionofmarginwouldnotbesimplyuniformasintheexample,butthebookmakertypicallyapplies
| moresophisticated | distortionoftheoddstosecureevenhigherstatistical |     |     |     |     |     |     | advantage. |     |     |     |
| ----------------- | ------------------------------------------------ | --- | --- | --- | --- | --- | --- | ---------- | --- | --- | --- |
4

| 2.4 Multiplicity |     |     | of Outcomes |     |     |     |     |     |     |     |     |     |     |
| ---------------- | --- | --- | ----------- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
So far we have assumed a binary coin-tossing game of two possible outcomes. Let us now generalize into
an n outcome game, such as throwing a die. This represents most real situations in sports betting, such
as the R = {Win,Draw,Loss} outcomes in soccer, or betting on the winner of a horse race with n horses
(Section 6.1). Moreover, one can potentially assume that the individual game outcomes are no longer
exclusive, such as betting on the first j horses, or “over” j goals in soccer for multiple different values of j.
O
To make the game representation more compact in such situations, a generic matrix representation
hasbeenproposed(Busseti et al.,2016), wherethe columnsofO representthe possibleoutcomeassets,and
rows represent the possible game results, i.e. joint realizations of all the outcomes. Each individual element
| in O then | represents | particular |     | odds | for each | outcome | realization. |     |     |     |     |     |     |
| --------- | ---------- | ---------- | --- | ---- | -------- | ------- | ------------ | --- | --- | --- | --- | --- | --- |
Additionally, we include an artificialrisk-free “cash”assetc,which allowsthe player to put money aside
safely. This also allows to model situations where leaving money aside can cost a small fraction of wealth
in every turn (caused e.g. by inflation), or possibility to increase the wealth by some interest rate (e.g. in a
savings account).
The betting strategy g (Section 2.1) can now thus always allocate the full amount of current wealth W
amongn availableoutcomeassets,n−1ofwhicharerisky,stochasticassets,and1being theaddedrisk-free
| cash asset | as  |     |     |     |     |     |     |     |     |     |     |     |     |
| ---------- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
:(pk,On)7→fn
|     |     |     |     | g   |     |     | where |     | f i | =1  |     |     | (2.16) |
| --- | --- | --- | --- | --- | --- | --- | ----- | --- | --- | --- | --- | --- | ------ |
k
Xi
where k is the number of possible worlds, i.e. there are k possible joint outcome realizations, in our proba-
bilisticgame. Oddsforeachoutcomeassetineachofthekworldrealizationswiththerespectiveprobabilities
| p=p ,p | ,...,p | can thus | be fully | specified |     | in the | columns | o as |     |     |     |     |     |
| ------ | ------ | -------- | -------- | --------- | --- | ------ | ------- | ---- | --- | --- | --- | --- | --- |
| 1 2    | k      |          |          |           |     |        |         | i    |     |     |     |     |     |
|        |        |          |          |           |     |        |         |      | o   |     | 1   |     |     |
i,1
|     |     |     |         |     |           |     |         |     | o  | i , 2 |  1  |     |        |
| --- | --- | --- | ------- | --- | --------- | --- | ------- | --- | --- | ------ | ----- | --- | ------ |
|     |     | O   | = o1    | o2  | ... o n−1 | c   | , where | o   | i = | ,      | c=    |     | (2.17) |
|     |     |     |         |     |           |     |         |     |     | . . .  | . ..  |     |        |
|     |     |     | (cid:2) |     |           |     | (cid:3) |     |    |       |     |     |        |
|     |     |     |         |     |           |     |         |     | o  | i,n   | 1   |     |        |
|     |     |     |         |     |           |     |         |     |    |       |     |     |        |
Example 2.3 Consider a football game, where we assume 3 outcomes as R = {W,D,L}, forming the 3
asset vectors o ,o ,o , where the bookmaker sets the odds to o ,o ,o , respectively. The odds matrix O,
|     | w   | d   | l   |     |     |     |     |     | w d | l   |     |     |     |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
c,
| including | the constant |         | cash asset | then    | looks | as  | follows. |      |         |     |             |     |        |
| --------- | ------------ | ------- | ---------- | ------- | ----- | --- | -------- | ---- | ------- | --- | ----------- | --- | ------ |
|           |              |         |            |         |       |     | o w      |      | 0       |     | 0           | 1   |        |
|           | O =          | o       | o o        | c       | where | o   | = 0     | , o | =o d, | o   | =0, c=1 |     | (2.18) |
|           |              | w       | d          | l       |       | w   |          | d    |         | l   |             |     |        |
|           |              | (cid:2) |            | (cid:3) |       |     | 0        |      | 0       |     | o l         | 1   |        |
|           |              |         |            |         |       |     |         |     |        |    |           |   |        |
To simplify notation in further sections, we will also define a modified odds matrix ρ corresponding to
excessodds,i.e. removingthereturnamountoftheplacedwageritself,resultinginnetprofitW(Section2),
as
|     |     |     |     |     |     | ρ=O−1 |     |     |     |     |     |     | (2.19) |
| --- | --- | --- | --- | --- | --- | ----- | --- | --- | --- | --- | --- | --- | ------ |
Note that in the example scenario the outcomes were exclusive, and the “one-hot” risky asset vectors
reflecttheirexclusivenature,whichconsiderablysimplifiesthecomputationofoptimalstrategies(Section4).
outcomes4
In this review, we generally assume individual matches with exclusive but varying outcome mul-
tiplicities (Section 6.1) to experimentally assess the properties of the strategies w.r.t. this dimension of the
problem.
| 2.4.1 Parallel |     | Games |     |     |     |     |     |     |     |     |     |     |     |
| -------------- | --- | ----- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
To further complicate the game, approaching the real betting setting even more closely, we can consider
multipledicebeingthrowninparallel,eachassociatedwithaparticularsetofoutcomesandodds. Naturally,
this reflects the reality of multiple games being open for betting at the same time. In popular sports, such
as soccer, it is not uncommon to have dozens of games available on the market simultaneously.
4Notethattheexclusiveness ofoutcomes doesnotholdinthefurtherscenarioswithparallelgames.
5

While we can surely consider each of the games separately,such a simplification can lead to sub-optimal
results. Although calculating with the true parallel nature of the opportunities can be computationally
demanding forsomeofthe strategies(Section4.3.1), itshouldallowto alleviatethe riskbydiversifyingover
awider portfolioateachtime stepofthe wealthprogression. Inthis review,weconsiderboththe sequential
and parallel scenarios to emulate realistic scenarios and evaluate the respective advantages (Section 6).
| 2.5 Betting | Dynamics |     |     |     |     |
| ----------- | -------- | --- | --- | --- | --- |
The betting dynamic represents the investment behaviour of the bettor w.r.t. her bankroll W in time t,
which has a major impact on the progressionof wealth. There are two basic cases of bankroll management
to be considered – (i) additive and (ii) multiplicative (Peters and Gell-Mann, 2016; Peters, 2011a).
| 2.5.1 Additive | dynamic |     |     |     |     |
| -------------- | ------- | --- | --- | --- | --- |
Additive dynamiccorrespondstoasimple fixedunit-basedinvestment,wherethe bettor’swagersaredecou-
pled from her current bankroll W t . To illustrate the setting, we can imagine that the bettor receives a fixed
unit(e.g. $1)amountofmoneyfromanexternalsourceatregulartime intervalsδt(suchasasalary),which
she repeatedly invests into the stochastic game of betting, and accumulates (additively) the prospective
returns w ·1 from the unit investment in the, separately held, bankroll W . Her wealth progressionin time
t t
| t can hence          | be seen as |         |          |           |        |
| -------------------- | ---------- | ------- | -------- | --------- | ------ |
|                      |            |         | W t =w t | ·1+W t−δt | (2.20) |
| 2.5.2 Multiplicative |            | dynamic |          |           |        |
In the multiplicative scenario, the bettor continuously reinvests the current wealth W t accumulated from
the previous betting investments, without any external source of profit. Hence her progressionof wealth in
| time t can | be seen as |     |        |           |        |
| ---------- | ---------- | --- | ------ | --------- | ------ |
|            |            |     | W t =w | t ·W t−δt | (2.21) |
ThemultiplicativedynamicsplaysanimportantroleintheKellycriterion(Section4.3),wherethemathemat-
icaloptimalityofthe strategyisderivedexactlyfromarepeatedplayofthe samegameinthe multiplicative
setting.
Asthe comparisonofthe twoapproachesappearsproblematic,due to the externalsourceofprofitinthe
additive scenario, we will further consider only the multiplicative reinvestment setting, which is also more
| realistic | and sound for | an independent | evaluation. |     |     |
| --------- | ------------- | -------------- | ----------- | --- | --- |
| 3 Related | works         |                |             |     |     |
The two most notable approaches to allocation of wealth across presented stochastic assets, i.e. match
outcomes in sports betting, were introduced by (i) Markowitz (1952), with his revolutionary concept of
balancing return and risk of a portfolio, and by (ii) Kelly Jr (1956), with a criterion to maximize the long-
| term growth | in a scenario | where the | same game is being | played repeatedly. |     |
| ----------- | ------------- | --------- | ------------------ | ------------------ | --- |
Followingthe Kelly criterion,the processof betting is closely connectedto informationtheory(Kelly Jr,
1956). Bell and Cover (1988), discuss a game-theoretical optimality of Kelly portfolios and a generalization
of the Kelly strategy to maximize the proportion of wealth relative to the total wealth among population
is discussed in (Lo et al., 2018). Additional mathematical properties were also explored in (Latane, 2011)
and (Breiman et al., 1961; Thorp, 2008). From the economical perspective, Kelly’s approach is often ex-
plained through the use of a logarithmic utility function, which was famously first introduced by Daniel
Bernoulliin(Bernoulli,2011),wherehepointedoutthatpeopledonotmaketheirdecisionsaccordingtothe
absolute payoff, but w.r.t. the logarithm thereof. In (Luenberger, 2011) the authors suggest that assuming
long-term goals, the logarithmic utility function is the only sensible choice for a utility function. While not
necessarily incorrect, the phenomenological explanation of the choice of logarithmic utility function seems
| somewhat | arbitrary, however. |     |     |     |     |
| -------- | ------------------- | --- | --- | --- | --- |
In (Peters, 2011b) a different view on the Kelly criterion was proposed, where the author criticized the
established evaluation of betting using the expected value of a portfolio, as it is based on the unrealistic
6

idea of “simultaneous” evaluation of the, often exclusive, outcomes. Instead of measuring the mean of a
statistical ensemble of possible outcomes, the author proposed to focus on what happens to a single player
as the same game is repeated in time, following the notion of ergodicity in dynamic systems (Peters, 2019).
The logarithmictransformationthenemergesasthe correctergodictransformationofdynamics ofthe game
in the classical reinvestment setting (Peters and Gell-Mann, 2016), providing a well-founded explanation
for the observed phenomenon. Given the mathematically elegant yet somewhat unrealistic setting, the
Kelly strategy has also been often criticised in many works (Samuelson, 1971, 2011; MacLean et al., 2010;
Samuelson, 1975).
3.1 Extensions of the formal strategies
The strategies of Markowitz and Kelly have been re-explored by researchers in a number of different ap-
plication scenarios and many useful modifications have been proposed since. Generally, the Markowitz’s
approachhastraditionallydominatedthe worldofquantitativefinance,while the Kelly’s approachhas been
more prominent in the sports betting industry. In (Smoczynski and Tomkins, 2010), a closed form solution
for the use of the Kelly strategywhenbetting onhorseracingwasexplored. Another practicalextensionfor
betting on multiple simultaneous games was discussed in a number of works (Whitrow, 2007; Grant et al.,
2008; Buchen and Grant, 2012), where various approximations for large bet aggregationswere proposed.
Modification of the Kelly strategy for betting exchanges is discussed in (Noon et al., 2013), where ad-
justments for both back and lay bets are presented. Additionally, the effect of commission and maximum
bet constraint on resulting growth rate is discussed. The Kelly problem is examined for spread betting
in (Chapman, 2007) and in (Haigh, 2000), where several counterintuitive effects are discussed when using
the Kelly strategyforspreadbetting. Markowitz’smodernportfoliotheory for soccerspreadbetting is then
discussed in (Fitt, 2009)
Another important stream of research are works investigating extensions of the Kelly strategy towards
the realisticsetting ofparameteruncertainty,suchas(Baker and McHale,2013). A practicalmethod to ad-
dress the problem are so-calledfractional Kelly strategies,the properties of which have been investigatedin
greatdetailintheworksof(MacLean, Thorp, Zhao and Ziemba,2011)and(MacLean et al.,1992).Peterson
(2017), presents a decoupled Kelly strategy combined with an additional risk measure. Kan and Zhou
(2007), introduced an optimal portfolio choice under parameter uncertainty for the modern portfolio theory
(MPT).InterestingmodificationswithsimilaraimsareBayesianextensionsoftheKellystrategyproposedin
(Browne and Whitt,1996;Balka et al.,2017;Chu et al.,2018). Similarly,approachesbasedonprobabilistic
risk constraints for limiting the probability of a “drawdown” were discussed in (Busseti et al., 2016) and
(Mulvey et al., 2011). Finally, limiting the worst-case probabilistic scenario using the framework of distri-
butionally robust optimization was explored in (Sun and Boyd, 2018) and in (Blanchet et al., 2018) for the
Markowitz’s strategy, respectively.
3.2 Predictive modelling
Since weconsiderpredictive sportsmodelling aseparateproblem,we onlybriefly reviewsomepapersonthe
topic, with an extra focus on models related to those used for experiments in this paper.
A traditional stream of research in predictive sports analytics are score-based models based on various
explicitstatisticalassumptions. AfootballpredictionmodelintroducedbyMaher(1982),buildsastatistical
model on the assumption that in a football match the goals are Poisson-distributed and those of the home
team are independent of those of the awayteam. The author also introducedthe notionof teams’attacking
anddefensivestrengthsandhowtousethemforforecastingofthematchresults. In(Dixon and Coles,1997),
theMaher’smodelisfurtherextendedanditisshowntomakeaprofitwhencombinedwithasimplebetting
strategy. The authors also used exponential time weighting to discount the effects of past results, while
in (Maher, 1982) the strength of the team is considered to be time-invariant. In (Rue and Salvesen, 2000),
the authors used a Brownian motion to bind together the strength parameters of the teams in consecutive
rounds. Themodelisthenusedforbetting withavariantofthe MPTstrategy. Egidi et al.(2018),presents
a hierarchical Bayesian Poisson model with the scoring rates of the teams being represented by convex
combinations of parameters estimated from historical data and betting odds. In (Groll and Abedieh, 2013)
7

the authors analyze the explanatory power of bookmakers’ odds using pairwise generalized linear mixed
Poisson model.
Another modern approach for match outcome predictions are non-parametric and feature-based ma-
chine learning models. Haghighat et al. (2013), provides a review of machine learning techniques used in
outcome predictions of sports events while pointing out some common problems and misconceptions. In
the horse racing domain, a popular logit-based model, combining both “fundamental features” and “odds-
derived” features into a single prediction system, was presented by Benter (2008). This model was also
a strong inspiration for the horse racing model evaluated in this paper. In the domain of soccer, a recent
review(Hubacek, Sourek and Zelezny,2019)discussesadiversityofthecommonapproaches. Notableexam-
ples include models from the 2017 Soccer Prediction Challenge (Dubitzky et al., 2019). The winning model
fromthechallengeutilizedaboostedtreelearnerbasedonanensembleofscore-derivedfeaturesandsimpler
rankingandstatisticalmodels (Hubacek, Sourek and Zelezny, 2019b). This model wasalsodirectly usedfor
the soccer betting experiments reported in this paper. In predictive basketball modelling, it is common to
use detailed box-score statistics that are available for the high exposure leagues. Based on diverse features,
Miljkovi´c et al. (2010), evaluated their model on the NBA, while Ivankovi´c et al. (2010) used a neural net-
worktopredictmatchoutcomesintheLeagueofSerbia. Anadvancedconvolutionalneuralarchitecturewas
then learned over a, so far biggest, set of basketball games in (Hubacek, Sourek and Zelezny, 2019a). We
| again directly | utilize | this       | basketball | model | in this paper. |     |
| -------------- | ------- | ---------- | ---------- | ----- | -------------- | --- |
| 4 Betting      |         | Strategies |            |       |                |     |
In the existing literature, the betting strategies range from simple informal techniques, such as flat betting,
totheformalapproaches,representedmainlybytheMarkowitz’sModernportfoliotheory(Markowitz,1952)
and the Kelly criterion (Kelly Jr, 1956), coming from an economical and information-theoretic views of the
| problem, respectively. |     |            |     |     |     |     |
| ---------------------- | --- | ---------- | --- | --- | --- | --- |
| 4.1 Informal           |     | Strategies |     |     |     |     |
In sports betting practice, most of the focus among punters is being put on the search for outcomes with
positive expected value (“value bets”), and the importance of the subsequent investment strategy has often
been neglected. Consequently, rather than formal strategies, one can encounter simplistic heuristics such
| as (Hubacek, | 2017): |     |     |     |     |     |
| ------------ | ------ | --- | --- | --- | --- | --- |
•
| Bet | a fixed | fraction | on favourable | odds. |     |     |
| --- | ------- | -------- | ------------- | ----- | --- | --- |
•
| Bet | a fixed | fraction | on the | opportunity | with | maximal expected value. |
| --- | ------- | -------- | ------ | ----------- | ---- | ----------------------- |
• Bet a fraction equal to the absolute discrepancy between player’s and bookmaker’s estimates.
• Bet a fraction equal to the relative discrepancy between player’s and bookmaker’s estimates.
•
| Bet | a fraction | equal | to the | estimated | probability | of winning. |
| --- | ---------- | ----- | ------ | --------- | ----------- | ----------- |
Lackinganyformalfoundation,theseapproacheshavebeenshowngenerallyinferiortotheformalstrate-
gies,boththeoreticallyandinpractice(Hubacek,2017). Forcompleteness,wechosetore-validatethereports
byselectingthe previouslybestperforminginformalstrategiesof(i)betting fractionw.r.t. the maximaldis-
crepancy (“AbsDisc”) and (ii) betting optimal fraction on the maximal expected value (“MaxEvFrac”) in
| our experiments |     | (Section  | 2).    |     |     |     |
| --------------- | --- | --------- | ------ | --- | --- | --- |
| 4.2 Modern      |     | Portfolio | Theory |     |     |     |
ModernPortfolioTheory(MPT)isastandardeconomicviewoftheproblembasedontheideaoftheexpected
valueoftheprofit,possiblytransformedbyautilityfunctionreflectingtheuser’sparticularpreferences. The
general idea behind MPT is that a portfolio f1 , i.e. a vector of assets f = f ,...,f , is superior to f2 , if
1 n
| its corresponding |     | expected | profit | (Section | 2) is at least | as great  |
| ----------------- | --- | -------- | ------ | -------- | -------------- | --------- |
|                   |     |          |        |          | E[ρ·f 1        | ]≥E[ρ·f 2 |
] (4.1)
8

|     |     |     | :Rn | →R  |     |     |     |     |     |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
and a given risk measure risk of the portfolio, w.r.t. the given odds, is no greater
|     |     |     |     |     | risk(f | 1 |ρ)≤risk(f | 2 |ρ) |     | (4.2) |
| --- | --- | --- | --- | --- | ------ | ------------ | ----- | --- | ----- |
This creates a partial ordering on the set of all possible portfolios. Taking the portfolios that no other
portfolioissuperiortogivesusa setof“efficientportfolios”Θ(Markowitz,1952). Insimpleterms,we trade
| off the | expected profit−risk |     | by  | maximizing | the                  | following |     |     |       |
| ------- | -------------------- | --- | --- | ---------- | -------------------- | --------- | --- | --- | ----- |
|         |                      |     |     | maximize   | (E[ρ·f]−γ·risk(f|ρ)) |           |     |     | (4.3) |
f∈Rn
| where γ | is a hyperparameter |     | reflecting |     | the user’s | preference | for risk. |     |     |
| ------- | ------------------- | --- | ---------- | --- | ---------- | ---------- | --------- | --- | --- |
In the most common setup, the risk of a portfolio f is measured through the expected total variance
of its profit Var[ρ·f] = fTΣf, based on the given covariance matrix Σn of net profit of the individual
n
assets. Note that in the case of independent outcomes (Section 2.4), this reduces to a diagonal matrix with
the variance of each binary asset’s profit, corresponding to the result r , following from the given odds o
|     |     |     |     |     |     |     |     | i   | i   |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
and the underlying Bernoulli distribution as Σ(i,i)=Pˆ(r )·(1−Pˆ(r ))·ρ2 . MPT can generally thus be
|           |                  |     |              |          |         | r             | i   | r i i,i |     |
| --------- | ---------------- | --- | ------------ | -------- | ------- | ------------- | --- | ------- | --- |
| expressed | as the following |     | maximization |          | problem |               |     |         |     |
|           |                  |     |              | maximize |         | E[ρ·f]−γ·fTΣf |     |         |     |
f∈Rn
|     |     |     |     |         |     | n   |          |     | (4.4) |
| --- | --- | --- | --- | ------- | --- | --- | -------- | --- | ----- |
|     |     |     |     | subject | to  | f   | =1, f ≥0 |     |       |
|     |     |     |     |         |     | i   | i        |     |       |
Xi=1
Apart from the variance Var[w] of the potential net returns w = ρ·f, different risk measures have
been proposed (Markowitz, 1952), such as standard deviation σ(w)= Var[w] and coefficient of variation
CV(w)= σ(w). Generally, there is no agreed-upon measure of risk andpthe choice is thus left to the user.
E[w]
TheMPTapproachisoftencriticizedforthedisputablechoiceofrisk,whichcanbeperceivedasaformal
weaknessoftheapproach(Peters and Gell-Mann,2016),sinceinmanydomainstheriskisnoteasytodefine.
Moreover,the direct maximization of expected profit can be misleading in games, where the distribution of
potentialprofitsishighlyskewed,i.e. wherethemeanprofitisverydifferentfromthemedian. Thissituation
naturally occurs in the multiplicative dynamics setting, where maximization of expected value may lead to
| undesirable | outcomes | (Peters | and      | Gell-Mann, | 2016). |     |     |     |     |
| ----------- | -------- | ------- | -------- | ---------- | ------ | --- | --- | --- | --- |
| 4.2.1       | Maximum  | Sharpe  | Strategy |            |        |     |     |     |     |
Apartfromthechoiceoftheriskmeasure,theinherentdegreeoffreedominMPTishowtoselectaparticular
portfoliofromthe efficientfrontierΘ (basedonthe choice ofγ). Perhapsthe mostpopularwayto avoidthe
dilemma is to select a spot in the pareto-frontwith the highest expected profits w.r.t. the risk. For the risk
| measure | of σ(w), this | is known | as  | the | “Sharpe | ratio”, generally | defined | as  |     |
| ------- | ------------- | -------- | --- | --- | ------- | ----------------- | ------- | --- | --- |
E[w]−r
f
(4.5)
σ(w)
where E[w] is the expected return of the portfolio, σ(w) is the standard deviation of the return, and r is
f
a “risk-free rate”. Since there is no risk-free investment in sports betting, we can neglect it and reformulate
| the optimization | problem | as  |     |     |     |     |     |     |     |
| ---------------- | ------- | --- | --- | --- | --- | --- | --- | --- | --- |
E[ρ·f]
maximize
|     |     |     |     |     | f∈Rn       | fTΣf |             |     |       |
| --- | --- | --- | --- | --- | ---------- | ---- | ----------- | --- | ----- |
|     |     |     |     |     |            | pn   |             |     | (4.6) |
|     |     |     |     |     | subject to | f    | i =1,f i ≥0 |     |       |
Xi=1
| the solution | of which | we will | further | refer | to as | the “MSharpe” | strategy. |     |     |
| ------------ | -------- | ------- | ------- | ----- | ----- | ------------- | --------- | --- | --- |
The variance-based choices of risk have been often criticized as they penalize excess losses as well as
excess returns, which is obviously undesirable. Moreover, the calculation of the MaxSharpe solution is also
quite sensitive to errors in the probabilistic estimates, and can often be biased towards extreme solutions,
requiring some additional form of control5. Nevertheless, it remains a very popular investment practice,
| which we | include in | our experiments. |     |     |     |     |     |     |     |
| -------- | ---------- | ---------------- | --- | --- | --- | --- | --- | --- | --- |
5E.g.
astrategywithnowagersplacedwouldhavezerovarianceresultingintoaninfiniteSharperatio.
9

| 4.3 Kelly | Criterion |     |     |     |     |     |     |
| --------- | --------- | --- | --- | --- | --- | --- | --- |
The Kelly criterion (Kelly Jr, 1956; Thorp, 2008) is based on the idea of expected multiplicative growth in
the reinvestment setting (Section 2.5.2), so that a portfolio f is chosen such that the long-term value of
the resulting, continuously reinvested, wealth W is maximal (in an infinite horizon of t). Note that in this
t
scenariowe assume that the same portfolio is going to be presentedat eachtime step. For its multiplicative
nature, it is also known as the geometric mean policy, emphasizing the contrast to the arithmetic mean
| approaches | based on | the expected | value. |     |     |     |     |
| ---------- | -------- | ------------ | ------ | --- | --- | --- | --- |
Thetwocan,however,belookedatsimilarlywiththeuseofalogarithmic“utilityfunction”,transforming
the geometric into the arithmetic mean, and the multiplicative into the additive setting, respectively. The
problem can then be again expressed by the standard means of maximizing the expected value as
|     |     |     | maximize | E[log(O·f)] |     |     |     |
| --- | --- | --- | -------- | ----------- | --- | --- | --- |
f∈Rn
n
|     |     |     | subject | to  | f i =1, | f i ≥0 |     |
| --- | --- | --- | ------- | --- | ------- | ------ | --- |
Xi=1
Note that, in contrast to MPT, there is no explicit term for risk here, as the notion of risk is inherently
encompassedin the growth-basedview ofthe wealth progression,i.e. the long-termvalue ofa portfolio that
is too risky will be smaller than that of a portfolio with the right risk balance (and similarly for portfolios
| that are | too conservative). |     |     |     |     |     |     |
| -------- | ------------------ | --- | --- | --- | --- | --- | --- |
Thecalculatedportfolioisthenprovablyoptimal,i.e. itaccumulatesmorewealththananyotherportfolio
chosen by any other strategy in the limit of t. However, this strong result only holds given, considerably
unrealistic, assumptions (Kelly Jr, 1956; Thorp, 2008; Peters and Gell-Mann, 2016). Similarly to MPT, we
assume to know the true probability distribution of game outcomes, and additionally we assume that:
| 1. we | are repeatedly | presented       | with the same | games. |     |     |     |
| ----- | -------------- | --------------- | ------------- | ------ | --- | --- | --- |
| 2. we | play for an    | infinite amount | of time.      |        |     |     |     |
Despite the fact that these conditions are impossible to meet in practice, the Kelly strategyis very popular,
and its various modifications (Section 5) are prevalent among bettors in practice.
| 4.3.1 | Quadratic | Approximation |     |     |     |     |     |
| ----- | --------- | ------------- | --- | --- | --- | --- | --- |
Exact numerical calculation of the Kelly strategy is often time-consuming, especially when numerous runs
throughalargedatasetofgamesisnecessary. Apracticalapproachtothisissuehasbeenproposed(Busseti et al.,
2016)basedonaquadraticapproximationoftheKelly’slogarithmicutilityusingtheTaylorseriesexpansion.
| Let us first | recall the | following. |     |     |     |     |     |
| ------------ | ---------- | ---------- | --- | --- | --- | --- | --- |
x2
|     |     |     | log(1+x)=x− |     | +... |     | (4.7) |
| --- | --- | --- | ----------- | --- | ---- | --- | ----- |
2
Next, following (Busseti et al., 2016), we make an assumption for the Taylor approximation that our net
profits are not too far from zero ρ · f ≈ 0 and express the logarithmic part of the Kelly criterion as
| follows  | (Busseti et al., | 2016).   |                     |     |     |     |       |
| -------- | ---------------- | -------- | ------------------- | --- | --- | --- | ----- |
|          |                  |          | log(O·f)=log(1+ρ·f) |     |     |     | (4.8) |
| allowing | us to proceed    | with the | Taylor expansion    | as  |     |     |       |
(ρ·f)2
|     |     |     | log(1+ρ·f)=ρ·f |     | −   | +... | (4.9) |
| --- | --- | --- | -------------- | --- | --- | ---- | ----- |
2
Now taking only the first two terms from the series we transform the expectation of logarithm into a new
| problem | definition as | follows |     |     |     |     |     |
| ------- | ------------- | ------- | --- | --- | --- | --- | --- |
(ρ·f)2
|     |     |     | maximize | E[ρ·f | −   | ]   |     |
| --- | --- | --- | -------- | ----- | --- | --- | --- |
|     |     |     | f∈Rn     |       |     | 2   |     |
(4.10)
n
|     |     |     | subject to |     | f =1.0, | f ≥0 |     |
| --- | --- | --- | ---------- | --- | ------- | ---- | --- |
|     |     |     |            |     | i       | i    |     |
Xi=1
10

We will further refer to this strategy as the “Quadratic Kelly”. Note that, interestingly, the problem can
| now be rewritten | to  |     |     |     |     |     |
| ---------------- | --- | --- | --- | --- | --- | --- |
1
|     |     |     | maximize | E[ρ·f]− | E[fT(ρ·ρT)f] | (4.11) |
| --- | --- | --- | -------- | ------- | ------------ | ------ |
2
f∈Rn
corresponding to the original MPT formulation from Equation 4.4 for the particular user choice of γ =
1. It follows from the fact that the geometric mean is approximately the arithmetic mean minus 1 of
| 2   |     |     |     |     |     | 2   |
| --- | --- | --- | --- | --- | --- | --- |
variance (Markowitz, 1952), providing further insight into the connection of the two popular strategies of
| Kelly and | Markowitz,respectively. |     |           |     |     |     |
| --------- | ----------------------- | --- | --------- | --- | --- | --- |
| 5 Risk    | Management              |     | Practices |     |     |     |
The core issue with the mathematical strategies is that their calculations are carried out as if the true
probabilitydistributionovertheoutcomeswasknown. Moreover,theyareoftensensitivetoeventheslightest
error in the estimates. Here we review simple remedies that have been proposed on top of the original
strategies to manage the extra risk stemming from the underlying errors, as well as more sophisticated
techniques incorporating the uncertainty of estimates directly into computation of the strategies.
| 5.1 Maximum |     | bet limit |     |     |     |     |
| ----------- | --- | --------- | --- | --- | --- | --- |
Constraining the maximal wager to a fixed value m is probably the most trivial risk-avoidingtechnique one
can encounter,which is probably also why it is the most prevalentone in practice. Moreover,the maximum
bet limit often comes from the side of the bookmaker, too, constraining the risk he undertakes w.r.t. each
bettor. We thus include this empirical method in our portfolio to see if saturating the invested amount by
a fixed threshold might actually improve the overallwealth progressionof the existing strategies if properly
tuned.
| 5.2 Fractional |     | Approaches |     |     |     |     |
| -------------- | --- | ---------- | --- | --- | --- | --- |
Fractioning is an example of a simple heuristic that is nevertheless very efficient in practice. The main idea
behind any “fractionalapproach”is to bet only a fraction ω of the calculated portfolio and leave the rest of
1−ω in the cash asset for security. We define such a trade-off index ω for a portfolio as
|     |     |     | f   | =ωf      | +(1−ω)f | (5.1) |
| --- | --- | --- | --- | -------- | ------- | ----- |
|     |     |     |     | ω 1..n−1 | n       |       |
where f corresponds to the risky part of the portfolio with stochastic assets and f is the cash asset,
1..n−1 n
| as introduced | in Section | 2.4. |     |     |     |     |
| ------------- | ---------- | ---- | --- | --- | --- | --- |
The fractional approach is mostly used with the Kelly strategy (MacLean, Ziemba and Blazenko, 2011;
Thorp, 2011), where for ω = 0.5 it is famously referred to as “half-kelly” by practitioners. Nevertheless,
the choice of ω should depend on the actual distributions and preferences for risk. The same idea of taking
only a fractionof the calculatedportfolio cangenerally be appliedto any strategy,including MPT,and it is
| overalluseful | whenever | our estimates | are | erroneous. |     |     |
| ------------- | -------- | ------------- | --- | ---------- | --- | --- |
| 5.3 Drawdown  |          | Constraint    |     |            |     |     |
A drawdownrepresentsa more involvedtechnique that actually modifies the originaloptimization problem.
The idea of drawdown is to incorporate a special probabilistic constraint into the Kelly strategy so as to
push the solution away from the more risky region near the ruin boundary. The choice of the boundary is
then left to the user’s preference as an input parameter into the optimization problem. The probabilistic
| boundary | is expressed | as the following | constraint |     |     |     |
| -------- | ------------ | ---------------- | ---------- | --- | --- | --- |
P(Wmin
|     |     |     |     | <α)≤β |     | (5.2) |
| --- | --- | --- | --- | ----- | --- | ----- |
t
expressing that the probability of our wealth falling below α can be at most β.
11

For the Kelly criterion, following the calculations from (Busseti et al., 2016), the constraint is approxi-
| mately satisfied | if           | the following | condition    | holds |       |                 |     |       |
| ---------------- | ------------ | ------------- | ------------ | ----- | ----- | --------------- | --- | ----- |
|                  |              |               | E[(O·f)−λ]≤1 |       | where | λ=log(β)/log(α) |     | (5.3) |
| Which we         | can reformat | as            |              |       |       |                 |     |       |
n
|     |     |     |     | log( | p ·(o | ·f )−λ)≤log(1) |     | (5.4) |
| --- | --- | --- | --- | ---- | ----- | -------------- | --- | ----- |
|     |     |     |     |      | i     | i i            |     |       |
Xi=1
which can be further simplified (Busseti et al., 2016) into the following constraint
n
|     |     |     |     | log( exp(log(p |     | ·(o ·f )−λ)))≤0 |     | (5.5) |
| --- | --- | --- | --- | -------------- | --- | --------------- | --- | ----- |
|     |     |     |     |                |     | i i i           |     |       |
Xi=1
| which we             | can finally | use in | a convex | optimization | program. |     |     |     |
| -------------------- | ----------- | ------ | -------- | ------------ | -------- | --- | --- | --- |
| 5.4 Distributionally |             |        | Robust   | Optimization |          |     |     |     |
Distributionally robust optimization (DRO) can be understood as a stochastic game between a player and
nature, where nature picks a distribution P from some predefined ambiguity set of distributions Π so as to
r
inflictmaximumdamageto theplayer’sutility. This fitsquite naturallythe settingofsportsbetting against
a fixed-odds bookmaker, where, given the opposing utilities of both, the bookmaker (nature) sets up the
odds so as to minimize player’s chances for profit. Generally, DRO is a paradigmfor decision making under
| uncertainty | where: |     |     |     |     |     |     |     |
| ----------- | ------ | --- | --- | --- | --- | --- | --- | --- |
1. The uncertain problem inputs are governed by a distribution that is itself subject to uncertainty.
| 2. The | distribution | is then | assumed | to belong | to  | an ambiguity | set Π. |     |
| ------ | ------------ | ------- | ------- | --------- | --- | ------------ | ------ | --- |
3. The ambiguity set contains all distributions that are compatible with the player’s prior information.
Pˆ,
Being aware of the uncertainty in her own estimates P = the player now modifies the optimization
|     |     |     |     |     |     | p   | r   |     |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
problem to account for the worst possible scenario within the given ambiguity set Π.
n
|     |     |     |     | maximize | min | p ·log(O | ·f) |     |
| --- | --- | --- | --- | -------- | --- | -------- | --- | --- |
|     |     |     |     | f∈Rn     | p∈Π | i        | i   |     |
Xi=1
n
|     |     |     |     | subject | to  | f i =1, f i | ≥0  |     |
| --- | --- | --- | --- | ------- | --- | ----------- | --- | --- |
Xi=1
The ambiguity set Π can be defined in a number of ways. In (Sun and Boyd, 2018), multiple definitions
areexploredinconnectiontotheKellystrategy,suchasPolyhedral,Ellipsoidal,orDivergencebased. Inthis
review, we further narrow our focus to the polyhedral ambiguity set, referred to as the “box” uncertainty
| set, which | can be defined | as  |     |     |     |     |     |     |
| ---------- | -------------- | --- | --- | --- | --- | --- | --- | --- |
n
|     |     | Π={p |     | i ||p i −P p | (r i )|≤η·P | p (r i ), | p i =1,p i ≥0} | (5.6) |
| --- | --- | ---- | --- | ------------ | ----------- | --------- | -------------- | ----- |
Xi=1
i.e. constrainingeachprobabilityp todifferbyuptoafactorofη fromthenominalplayer’sestimateP (r )
|                    |     |            |     | i   |     |     |     | p i |
| ------------------ | --- | ---------- | --- | --- | --- | --- | --- | --- |
| of the probability | of  | result R=r | .   |     |     |     |     |     |
i
6 Experiments
The main purpose of this review is to assess the performance of the individual strategies (Section 4) and
their risk modifications (Section 5) in various realistic settings (Section 2) on real data. We recall the used
strategies, describe the datasets, evaluation protocol, and discuss the conducted experiments with their
results.
12

The strategies for the experiments were chosen with the aim to represent the diverse portfolio of ap-
proaches occurring in practice, with the goal to provide an unbiased statistical assessment of their per-
formance limits. The particular strategies chosen with their respective hyper-parameters are specified in
Table 1.
|     | Strategy |     |     |     |          |             | Description |              |      | Hyperparameters |      |
| --- | -------- | --- | --- | --- | -------- | ----------- | ----------- | ------------ | ---- | --------------- | ---- |
|     | AbsDisc  |     |     |     | absolute | discrepancy |             | bet (Section | 4.1) |                 | None |
MaxEvFrac max. EV outcome with fractioning (Section 4.1) ω ∈[0,1]
|     | Kelly   |     |     |          | original | Kelly       | strategy | (Section | 4.3)   |     | None |
| --- | ------- | --- | --- | -------- | -------- | ----------- | -------- | -------- | ------ | --- | ---- |
|     | MSharpe |     |     | original |          | max. Sharpe | ratio    | (Section | 4.2.1) |     | None |
KellyFrac Kelly strategy with fractioning (Section 5.2) ω ∈[0,1]
|     | MSharpeFrac |     |     |     | max. | Sharpe | with | fractioning |     |     | ω ∈[0,1] |
| --- | ----------- | --- | --- | --- | ---- | ------ | ---- | ----------- | --- | --- | -------- |
KellyFracMax Kelly with fractioning and limiting (Section 5.1) ω ∈[0,1], m∈[0,1].
MSharpeFracMax max. Sharpe with fractioning and limiting ω ∈[0,1], m∈[0,1].
KellyDrawdown Kelly with the drawdown constraint (Section 5.3) α, β ∈[0,1]
KellyRobust Kelly with distributionally robust optimization η ∈[0,1].
|     |     |     | Table | 1:  | Evaluated | strategies |     | and their | hyperparameters |     |     |
| --- | --- | --- | ----- | --- | --------- | ---------- | --- | --------- | --------------- | --- | --- |
6.1 Datasets
We collected3datasetsofdifferentpropertiesfrom3differentsports-horseracing,basketball,andfootball,
each containing a significant number of “matches” (races and games) for statistical evaluation. Each of the
datasets is further accompanied with realistic models’ predictions tuned specifically for each domain. Since
our focus here is purely on the betting strategies,we do not elaborate on the models in details beyond their
predictive performances, which naturally influence the performance of the strategies, too. For each of the
| datasets, | we present |     | the following |     | key properties. |     |     |     |     |     |     |
| --------- | ---------- | --- | ------------- | --- | --------------- | --- | --- | --- | --- | --- | --- |
•
|     | size - Dataset |     | size (i.e. | the | number | of matches). |     |     |     |     |     |
| --- | -------------- | --- | ---------- | --- | ------ | ------------ | --- | --- | --- | --- | --- |
•
|     | acc b - Accuracy |     | of the | bookmaker |     | b.  |     |     |     |     |     |
| --- | ---------------- | --- | ------ | --------- | --- | --- | --- | --- | --- | --- | --- |
•
|     | acc p - Accuracy |     | of the | player | p (i.e. | the predictive |     | model). |     |     |     |
| --- | ---------------- | --- | ------ | ------ | ------- | -------------- | --- | ------- | --- | --- | --- |
•
|     | n - Number | of  | possible | match | outcomes | (n=|R|). |     |     |     |     |     |
| --- | ---------- | --- | -------- | ----- | -------- | -------- | --- | --- | --- | --- | --- |
•
|     | odds - Range | of  | the offered |     | odds. |     |     |     |     |     |     |
| --- | ------------ | --- | ----------- | --- | ----- | --- | --- | --- | --- | --- | --- |
•
|     | margin | - Average | margin | present |     | in the | odds. |     |     |     |     |
| --- | ------ | --------- | ------ | ------- | --- | ------ | ----- | --- | --- | --- | --- |
•
|     | A KL - Kullback-Leibler |     |     | advantage |     | of the | player. |     |     |     |     |
| --- | ----------------------- | --- | --- | --------- | --- | ------ | ------- | --- | --- | --- | --- |
The A is a statistical measure of the difference of the predictive performances (cross-entropy) of the
KL
player and the bookmaker, respectively. The metric was chosen as it plays a key role in the performance
of the original Kelly strategy, where the growth of profit can be proved directly proportional to the KL
| advantage | (Cover | and    | Thomas, | 2012). |     |     |     |     |     |     |     |
| --------- | ------ | ------ | ------- | ------ | --- | --- | --- | --- | --- | --- | --- |
| 6.1.1     | Horse  | Racing |         |        |     |     |     |     |     |     |     |
The data for horse racing were collected from the Korean horse racing market (KRA) and provide 2700
races. The target market of the dataset is the “win pool”, representing betting for the horse winning the
race. The schedule and participation of individual horses in the races varies considerably. Moreover, there
is a varying total number of horses, and thus outcomes n, in each race, creating an interesting challenge for
the strategies. We thus assumeeachraceas a completely independent investmentopportunity andoptimize
13

size acc acc n odds margin A
p b KL
2700 0.512 0.503 ∈[6,16] ∈[1.0,931.3] 0.2 ≈0.0022
Table 2: Horse racing dataset properties
the strategiesaccordingly. Themodelusedwasaformofconditionallogisticregressionovervariousfeatures
of the horses (Section 3.2). The particular dataset properties are specified in Table 2.
The specifics of the horse racing dataset come mainly from the fact that it actually originates from a
parimutuel market, meaning that the wagers are put into a shared pool from which a certain portion is
removedas a profit for the house (margin). Nevertheless,we convertit into the discussedfixed-odds setting
byassumingthelastavailablestateofthemoneypooltogetthepossiblepayoffs/odds(Hausch et al.,2008).
As a result, the “bookmaker’s” estimate in this case is hence made up entirely from public opinion, and is
noticeably less accurate. This provides space for statistical models to gain predictive KL-advantage on the
one hand, however,on the other hand, the margin is also considerably higher.
6.1.2 Basketball
Next domain we selected is basketball, where we collected box score data from matches in the US National
BasketballAssociation(NBA).Thedatasetconsistsof16000gamesrangingfromtheyear2000to2015. The
NBA league has a regularschedule ofthe matches, where eachteamplays repeatedly with everyother team
in so-called “rounds”. To emulate the market setting in a realistic fashion, we assume rounds as groups of
10scheduledmatchestorepeatedlyappearonthe marketinparallel(Section2.4.1). Thetargetmarkethere
was the “money-line”, i.e. betting on the winner of each match. The specifics of the data then comes from
the fact that there are only 2 outcomes in the game, directly corresponding to the most basic coin-tossing
setup of the problem (Section 2). The model used was a convolutional neural network based on detailed
statistics of the individual players and teams (Hubacek, Sourek and Zelezny, 2019a). The odds then come
from the closing line of the Pinnacle 6 bookmaker. Notice that in this case the model is not as accurate as
the bookmaker,and is thus in a generalKL-disadvantage. The particular datasetproperties are specified in
Table 3.
size acc acc n margin odds A
p b KL
16000 0.68 0.7 2 0.038 ∈[1.01,41] ≈−0.0146
Table 3: Basketball dataset properties
6.1.3 Football
Thefootballdatasetconsistsof32000matchescollectedfromvariousleaguesallovertheworld. Theschedule
ineachfootballleagueissimilarinspirittothatoftheNBA,andsoweagainassumethemarketsettingwith
10parallelgames(Section2.4.1). Thetargetmarketwasagainmoney-linebetting. Theoutcomesinfootball
include a draw, resulting in a moderate n = 3 setting. Interestingly, the original dataset (Dubitzky et al.,
2019) containedmerely the historicalresults of the matches, and the model has thus been built purely from
score-derived features. Particularly, the model was a form of gradient-boosted trees learner, winning the
2017’s Soccer prediction challenge (Dubitzky et al., 2019). The odds were again provided by Pinnacle but,
this time, we took the more favourable opening line. Despite varying over different leagues, the overall
margin is slightly lower than in basketball, and the model in a slightly lower, yet still considerable, KL
disadvantage. The particular dataset properties are specified in Table 4.
6https://www.pinnacle.com/
14

|                |     | size     |       | acc p acc b | n margin |         | odds       | A KL    |
| -------------- | --- | -------- | ----- | ----------- | -------- | ------- | ---------- | ------- |
|                |     | 32000    | 0.523 | 0.537       | 3 0.03   |         | ∈[1.03,66] | ≈−0.013 |
|                |     |          |       | Table 4:    | Football | dataset | properties |         |
| 6.2 Evaluation |     | Protocol |       |             |          |         |            |         |
The models providing the probabilistic estimates were trained following the natural order of the matches in
time, so that all of their estimates are actual future predictions, i.e. out-of-sample test outputs for matches
| unseen in the | training | phase. |     |     |     |     |     |     |
| ------------- | -------- | ------ | --- | --- | --- | --- | --- | --- |
Forthe actualoptimizationproblemsoftheindividualstrategies,wehavechosentoworkwiththe cvxpy
(Diamond and Boyd,2016)asthe mainoptimizationframework. Foreachstrategy,wefirstsolvedthe given
problemusingtheEmbeddedConicSolver(ECOS)(Domahidi et al.,2013),andshouldanumericalproblem
arise,weproceedwithsolvingtheproblemusingtheSplittingConicSolver(SCS)(O’Donoghue et al.,2016).
While many of the chosen strategies (Table 1) contain hyperparametersto be set, we additionally tuned
each for the best possible performance via grid-search, too. The individual hyperparameter ranges for the
grid-searchcanbefoundinTable1. Toprovideanunbiasedestimateoftheiractualperformanceinpractice,
wealsofollowedastrictevaluationprotocolforeachofthestrategies. Thismeansthatwehave(i)spliteach
dataset into training and testing subsets, (ii) found the best hyperparameter setting on the training subset,
| and (iii) evaluated |     | the fixed | setting | on the | test subset. |     |     |     |
| ------------------- | --- | --------- | ------- | ------ | ------------ | --- | --- | --- |
Tomaketheoutputprofitmeasures(Section6.2.2)morerobust,boththetrainingandtestingisevaluated
by generating 1000 separate “runs” through each subset, where the sequence of games is randomly reshuf-
fled and 10% of games are randomly removed each time (the split between train and test always remains
respected). We hence evaluate properties of each strategy on 1000 separate wealth investment trajectories
| through previously   |     | unseen | games.    |     |     |     |     |     |
| -------------------- | --- | ------ | --------- | --- | --- | --- | --- | --- |
| 6.2.1 Hyperparameter |     |        | Selection |     |     |     |     |     |
Tochoosethebestpossiblestrategysettingonthetrainset,welookedforhyperparameterswiththefollowing
criteria
|     |     |     |     | maximize |     | median(W | )   |     |
| --- | --- | --- | --- | -------- | --- | -------- | --- | --- |
f
|     |     |     |     | subject | to  | Q >0.9 |     |     |
| --- | --- | --- | --- | ------- | --- | ------ | --- | --- |
5
i.e. we alwayschosea strategythat reachedthe maximummedianfinalwealth, giventhat no morethan5%
of the wealth trajectories did not fall below 90% of the final wealth. Hyperparameter settings that did not
meet the required criterion were simply removed from consideration. While the presented hyperparameter
selection criteria might seem somewhat arbitrary and could be argued, our aim was to follow the natural
desiderata of wealth progression for bettors in practice. That is to mainly prevent the occurrence of ruin
(“survival first”), and then maximize the potential profits for the typical (median) bettor.
| 6.2.2 Evaluation |     | Metrics |     |     |     |     |     |     |
| ---------------- | --- | ------- | --- | --- | --- | --- | --- | --- |
Fortheactualfinalevaluationofthe strategiesonthetestset, wechosearangeofdiversemetricstoprovide
more insights into the properties of the individual strategies and game settings. The metrics are as follows
| • median(W | )   | - median | final | wealth position. |     |     |     |     |
| ---------- | --- | -------- | ----- | ---------------- | --- | --- | --- | --- |
f
| • mean(W | ) - | mean | final wealth | position. |     |     |     |     |
| -------- | --- | ---- | ------------ | --------- | --- | --- | --- | --- |
f
| • min(W | ) - lowest | wealth | position. |     |     |     |     |     |
| ------- | ---------- | ------ | --------- | --- | --- | --- | --- | --- |
i
| • max(W | ) - maximal |     | wealth | position. |     |     |     |     |
| ------- | ----------- | --- | ------ | --------- | --- | --- | --- | --- |
i
| • sigma(W | ) - | standard | deviation | of the | final wealth | positions. |     |     |
| --------- | --- | -------- | --------- | ------ | ------------ | ---------- | --- | --- |
f
| • ruin | % - ruin | percentage |     | of wealth trajectories |     |     |     |     |
| ------ | -------- | ---------- | --- | ---------------------- | --- | --- | --- | --- |
15

forwhichwedefinearuinsituationasfallingbelow0.01%oftheinitialbankW atleastonceduringtheentire
0
investment period. Note that as opposed to the original definition of ruin in the Kelly strategy (Kelly Jr,
1956),wehavechosenasmallnon-zero threshold,sinceinpracticethereisalowamountofmoneyeffectively
causing the inability to place a minimal bet, which is a constraint often present in the market.
6.3 Results
Finally, we present performances (Section 6.2.2) of the individual strategies (Section 6) over each of the
datasets (Section 6.1). Apart from the evaluation metrics in the final state of wealth progression W f , we
present the summarized wealth progressiontrajectories for a selected “best” strategy with maximal median
finalwealthforeachofthedatasets,todemonstratetheoverallbankrolldynamics. Theevaluationmetricsfor
horse racing, basketball, and football datasets are presented in Table 5, Table 6, and Table 7, respectively.
The wealth progression trajectories for the best strategies are then displayed in Figure 2, Figure 3 and
Figure 4, respectively.
strategy median(W ) mean(W ) min(W ) max(W ) sigma(W ) ruin %
|                |              |        | f   |      | f      | i   |        | i    | f   |      |
| -------------- | ------------ | ------ | --- | ---- | ------ | --- | ------ | ---- | --- | ---- |
|                | AbsDisc      | 0.0019 |     | 0.03 | 4e-08  |     | 27.1   | 0.04 |     | 85.2 |
|                | MaxEvFrac    | 0.86   |     | 2.13 | 2e-09  |     | 711    | 4.7  |     | 36.1 |
|                | Kelly        | 4.11   |     | 15.6 | 7e-05  |     | 2167.8 | 59.8 |     | 0.6  |
|                | MSharpe      | 3.92   |     | 17.8 | 9e-06  |     | 2231.1 | 48.3 |     | 12.1 |
|                | KellyFrac    | 3.39   |     | 14.2 | 0.003  |     | 213.2  | 32.1 |     | 0    |
|                | MSharpeFrac  | 3.28   |     | 16.9 | 8e-05  |     | 253.3  | 26.5 |     | 0.2  |
|                | KellyFracMax | 3.49   |     | 13.8 | 0.0057 |     | 168.1  | 29.3 |     | 0    |
| MSharpeFracMax |              | 3.41   |     | 15.2 | 0.0065 |     | 194.3  | 25.4 |     | 0    |
| KellyDrawdown  |              | 3.3    |     | 13.7 | 0.009  |     | 112.4  | 22.4 |     | 0    |
|                | KellyRobust  | 2.97   |     | 4.1  | 0.08   |     | 77.3   | 7.2  |     | 0    |
Table 5: Final wealth statistics of the strategies in the horse racing scenario (Section 6.1.1).
40
30
htlaeW
20
10
0
|     | 0 100 | 200 | 300 | 400 500 | 600 | 700 | 800 900 | 1000 | 1100 | 1215 |
| --- | ----- | --- | --- | ------- | --- | --- | ------- | ---- | ---- | ---- |
Races
Figure 2: Wealth progressionof the KellyFracMax strategy in the horse racing scenario (Section 6.1.1).
16

strategy median(W ) mean(W ) min(W ) max(W ) sigma(W ) ruin %
f f i i f
Kelly 9.1e-6 1.8e-05 1.9e-20 3312.2 1.7e-05 100
MSharpe 1.3e-06 5.1e-05 4.1e-21 2911 9.7e-06 100
KellyFrac 2.4 2.7 0.11 24.1 1.34 0
MSharpeFrac 1.24 1.97 0.002 19.6 0.85 0
KellyFracMax 2.3 2.5 0.13 20.9 1.27 0
MSharpeFracMax 1.2 1.7 0.008 12.1 0.56 0
KellyDrawdown 2.21 2.9 0.14 29.1 1.3 0
KellyRobust 1.39 1.46 0.23 10.9 0.45 0
Table 6: Final wealth statistics of the strategies in the basketball scenario (Section 6.1.2).
5
4
3
2
1
0
0 1000 2000 3000 4000 5000 6000 7200
Games
htlaeW
Figure 3: Wealth progressionof the KellyFrac strategy in the basketball scenario (Section 6.1.2).
strategy median(W ) mean(W ) min(W ) max(W ) sigma(W ) ruin %
f f i i f
Kelly 2.3e-09 5.2e-08 1.6e-21 5844.2 2.7e-07 100
MSharpe 1.8e-10 3.0e-07 5.9e-27 2617 4.2e-07 100
KellyFrac 10.05 11.8 0.03 182 9.7 0
MSharpeFrac 9.9 13.6 0.016 211 9.1 0
KellyFracMax 10.03 11.2 0.007 144 9.2 0
MSharpeFracMax 10.1 13.1 0.005 193 8.7 0
KellyDrawdown 10.25 12.4 0.09 122 9.3 0
KellyRobust 6.2 7.3 0.28 27.7 5.6 0
Table 7: Final wealth statistics of the strategies in the football scenario (Section 6.1.3).
Firstly, the results of our experiments confirm that the, regularly used, informal betting strategies (Sec-
tion4.1)areclearlyinferiortoalltheformalstrategies,inagreementwiththepreviousreports(Hubacek, Sourek and Zelezny,
2019a). Moreover, they often lead to ruin even in a situation with statistical model advantage, as reported
17

40
30
20
10
0
0 1000 2000 3000 4000 5000 6000 7000 8000 9000 10000 11000 12000 13000 14400
Matches
htlaeW
Figure 4: Wealth progressionof the KellyDrawdown strategy in the football scenario (Section 6.1.3).
for the horse racing dataset in Table 2, for which we decided not to include them further.
As expected, the formal strategies based on Modern Portfolio Theory (MPT) (Section 4.4) and Kelly
Criterion (Section 4.3) performed reasonably in the setting with a statistical advantage A of having a
KL
moreprecisemodel. However,sincetheyarebasedonunrealisticmathematicalassumptions,theiractualrisk
profilemightbe unexpectedinpractice. Usinganyoftheproposedpracticesforadditionalriskmanagement
(Section 5) generally led to a considerably lower volatility while keeping the wealth progressionof a typical
(both mean and median) bettor reasonably high. Also, following the mathematical properties of the pure
form of both the strategies, they both lead to a certain ruin in scenarios without statistical A advantage
KL
of the model, which is exhibited in practice, too (Table 3, Table 4).
Ontheotherhand,asmartstrategymodificationcangenerateprofitseveninthestatisticallydisadvanta-
geousscenarios,asmeasuredbytheA . Naturally,thisdoesnotholduniversallyandparticularproperties
KL
ofthe underlying models mustbe considered,too,since there aresurelydisadvantageousscenarioswhereno
strategy can make profits by any means (Example 2.1).
The insights from the experiments regarding the discord between the approaches of MPT and Kelly
roughlyfollow the intuitions behind the individual strategies. Thatis that the strategiesbasedon the Kelly
criterion (Section 4.3) result in a generally higher median final wealth, while strategies based on the MPT
(Section4.2)resultinagenerallyhighermean finalwealth,correspondingtothe underlyingexpected value-
basedmotivation. Interestingly,inthefootballdataset(Table4)themeanfinalwealthperformanceofMPT
is slightly lower than that of the Kelly-based strategies. However, we should note that the hyperparameter
selection criteria (Section 6.2.1) can also be considered slightly biased in favour of the Kelly approaches.
From a practical perspective, the drawdown modification of the Kelly criterion (Section 5.3) seemed to
perform very similarly to the, much less sophisticated, fractional approach(Section 5.2), further supporting
its popular use in practice. While the distributionally robust modification of Kelly (Section 5.4) achieved
generally lowest final wealth scores, it was also the overall most stable strategy with the highest minimal
final wealth. This is in complete accordance with its pessimistic underlying setting optimizing for the worst
case scenario, which might be appealing to highly risk-aversebettors.
18

7 Conclusions
Inthisexperimentalreview,weinvestigatedthetwomostprominentstreamsofbettinginvestmentstrategies
based on the views of the Modern PortfolioTheory and the Kelly criterion,together with a number of their
popular modifications aimed at additional risk management in practice, where their original underlying
mathematical assumptions do not hold. We tested the strategies on 3 large datasets from 3 different sports
domains of horse racing, basketball, and football, following a strictly unified evaluation protocol to provide
unbiased estimates of the performance of each method while tuning their hyperparameters.
The results of our experiments suggest the superiority of the formal mathematical approaches over the
informalheuristics,whichareoftenusedinpractice,however,theexperimentsalsorevealedtheirweaknesses
stemmingfromthe unrealisticmathematicalassumptions,particularlytheknowledgeofthe trueprobability
distribution over the match outcomes. Consequently, when used in their plain original form, the formal
strategies, i.e. the maximum Sharpe and Kelly, proved infeasible in almost all practical scenarios with un-
certain probability estimates. Particularly, the theoretically optimal strategies often led to ruin instead of
maximal profit, calling for the need of the additional risk management practices. The results of the subse-
quentmodificationsofthe optimalstrategiesthensuggestedthatreasonabletrade-offsinwealthprogression
canbe found in actualbetting practice with the appropriatetechniques, evenin scenarioswith worsemodel
predictions than that of the bookmaker.
Basedontheexperiments,weconcludethat,forcommonpracticalpurposes,themostsuitableoptionout
of the strategies reviewedseems to be the fractional Kelly, given that the fraction hyperparameter has been
properlytunedtoreflecttheamountofuncertaintyineachparticularproblemsetting. Theapproachachieved
the best, or close to the best, performance as evaluated by the chosen metrics in most of our experiments
while being comparatively simpler than the other strategies. Our findings thus further support its common
use in betting practice. The other common practice of setting a maximum bet limit was inconclusive as it
improvedthe overallresults in some domains (Table 5) while decreasingthe profits in others(Table 6). The
distributionally robust Kelly strategy then proved to be the safest in all of the experiments, and can thus
be suggested to extremely risk-averse practitioners. The second safest strategy was then to incorporate the
drawdown constraint, which also proved quite efficient in trading of the security for profit.
Acknowledgments
The authors acknowledge support by Czech Science Foundation grant. no 20-29260S.
References
Baker,R.D.andMcHale,I.G.(2013),‘Optimalbettingunderparameteruncertainty: ImprovingtheKelly
criterion’, Decision Analysis 10(3), 189–199.
Balka,J.,Desmond,A.etal.(2017),KellyInvestingwithIterativelyUpdatedEstimatesofthe Probability
of Success, PhD thesis.
Bell,R.andCover,T.M.(1988),‘Game-theoreticoptimalportfolios’,ManagementScience 34(6),724–733.
Benter,W.(2008),Computerbasedhorseracehandicappingandwageringsystems: areport,in ‘Efficiency
of racetrack betting markets’, World Scientific, pp. 183–198.
Bernoulli,D.(2011),Expositionofanew theoryonthe measurementofrisk,in ‘TheKellyCapitalGrowth
Investment Criterion: Theory and Practice’, World Scientific, pp. 11–24.
Blanchet, J., Chen, L. and Zhou, X. Y. (2018), ‘Distributionally robust mean-variance portfolio selection
with wassersteindistances’, arXiv preprint arXiv:1802.04885 .
Breiman, L. et al. (1961), Optimal gambling systems for favorable games.
Browne, S. and Whitt, W. (1996), ‘Portfolio choice and the bayesian Kelly criterion’, Advances in Applied
Probability 28(4), 1145–1176.
19

Buchen, P. W. and Grant, A. (2012), ‘A comparison of simultaneous betting strategies.’, Journal of Gam-
| bling Business |     | & Economics |     | 6(2). |     |     |     |
| -------------- | --- | ----------- | --- | ----- | --- | --- | --- |
Busseti, E., Ryu, E. K. and Boyd, S. (2016), ‘Risk-constrained Kelly gambling’, arXiv preprint
| arXiv:1603.06183 |     | .   |     |     |     |     |     |
| ---------------- | --- | --- | --- | --- | --- | --- | --- |
Chapman,S.(2007),‘TheKellycriterionforspreadbets’,IMAjournalofappliedmathematics 72(1),43–51.
Chu, D., Wu, Y. and Swartz, T. B. (2018), ‘Modified Kelly criteria’, Journal of Quantitative Analysis in
| Sports | 14(1), 1–11. |     |     |     |     |     |     |
| ------ | ------------ | --- | --- | --- | --- | --- | --- |
Cover,T. M. and Thomas, J. A. (2012), Elements of Information Theory, John Wiley & Sons.
Diamond, S. and Boyd, S. (2016), ‘CVXPY: A Python-embedded modeling language for convex optimiza-
| tion’, The | Journal | of  | Machine | Learning | Research | 17.1 (2016): | 2909-2913 |
| ---------- | ------- | --- | ------- | -------- | -------- | ------------ | --------- |
Dixon,M.J.andColes,S.G.(1997),‘Modellingassociationfootballscoresandinefficienciesinthefootball
betting market’, Journal of the Royal Statistical Society: Series C (Applied Statistics) 46(2), 265–280.
Domahidi, A., Chu, E. and Boyd, S. (2013), Ecos: An socp solver for embedded systems, in ‘Control
| Conference | (ECC), | 2013 | European’, |     | IEEE, | pp. 3071–3076. |     |
| ---------- | ------ | ---- | ---------- | --- | ----- | -------------- | --- |
Dubitzky, W., Lopes, P., Davis, J. and Berrar, D. (2019), ‘The open international soccer database for
| machine | learning’, | Machine |     | Learning | 108(1), | 9–28. |     |
| ------- | ---------- | ------- | --- | -------- | ------- | ----- | --- |
Egidi, L., Pauli, F. and Torelli, N. (2018), ‘Combining historical data and bookmakers’ odds in modelling
| football | scores’, | Statistical |     | Modelling | 18(5-6), | 436–459. |     |
| -------- | -------- | ----------- | --- | --------- | -------- | -------- | --- |
Fitt, A. D. (2009), ‘Markowitz portfolio theory for soccer spread betting’, IMA Journal of Management
| Mathematics | 20(2), |     | 167–184. |     |     |     |     |
| ----------- | ------ | --- | -------- | --- | --- | --- | --- |
Grant, A., Johnstone, D. and Kwon, O. K. (2008), ‘Optimal betting strategies for simultaneous games’,
| Decision | Analysis | 5(1), | 10–18. |     |     |     |     |
| -------- | -------- | ----- | ------ | --- | --- | --- | --- |
Groll, A. and Abedieh, J. (2013), ‘Spain retains its title and sets a new record–generalized linear mixed
models on european football championships’, Journal of Quantitative Analysis in Sports 9(1), 51–66.
Haghighat, M., Rastegari, H. and Nourafza, N. (2013), ‘A review of data mining techniques for result
prediction in sports’, Advances in Computer Science: an International Journal 2(5), 7–12.
Haigh,J.(2000),‘TheKellycriterionandbetcomparisonsinspreadbetting’,JournaloftheRoyalStatistical
| Society: | Series | D (The | Statistician) |     | 49(4), | 531–539. |     |
| -------- | ------ | ------ | ------------- | --- | ------ | -------- | --- |
Hausch, D. B., Lo, V. S. and Ziemba, W. T. (2008), Efficiency of racetrack betting markets, Vol. 2, World
Scientific.
Hubacek, O. (2017), Exploiting betting market inefficiencies with machine learning,Master’s thesis, Czech
| Technical | University, |     | Faculty | of  | Electrical Engineering. |     |     |
| --------- | ----------- | --- | ------- | --- | ----------------------- | --- | --- |
Hubacek, O., Sourek, G. and Zelezny, F. (2019), ‘Score-based soccer match outcome modeling–an experi-
| mental | review’, | MathSport |     | International | .   |     |     |
| ------ | -------- | --------- | --- | ------------- | --- | --- | --- |
Hubacek,O.,Sourek,G.andZelezny,F.(2019a),‘Exploitingsports-bettingmarketusingmachinelearning’,
| International | Journal |     | of Forecasting |     | 35(2), 783–796. |     |     |
| ------------- | ------- | --- | -------------- | --- | --------------- | --- | --- |
Hubacek, O., Sourek, G. and Zelezny, F. (2019b), ‘Learning to predict soccer results from relational data
| with gradient | boosted |     | trees’, | Machine | Learning | 108(1), 29–47. |     |
| ------------- | ------- | --- | ------- | ------- | -------- | -------------- | --- |
Ivankovi´c,Z.,Rackovi´c,M.,Markoski,B.,Radosav,D.andIvkovi´c,M.(2010),Analysisofbasketballgames
using neural networks, in ‘Computational Intelligence and Informatics (CINTI), 2010 11th International
| Symposium | on’, | IEEE, | pp. | 251–256. |     |     |     |
| --------- | ---- | ----- | --- | -------- | --- | --- | --- |
20

Kan, R. and Zhou, G. (2007), ‘Optimal portfolio choice with parameter uncertainty’, Journal of Financial
| and Quantitative |     | Analysis | pp. 621–656. |     |     |     |
| ---------------- | --- | -------- | ------------ | --- | --- | --- |
Kelly Jr, J. L. (1956), ‘A new interpretation of information rate’, The Bell System Technical Journal .
Latane, H. A. (2011), Criteria for choice among risky ventures, in ‘The Kelly capital growth investment
| criterion: | theory | and practice’, | World | Scientific, | pp. | 35–46. |
| ---------- | ------ | -------------- | ----- | ----------- | --- | ------ |
Lo,A.W.,Orr,H.A.andZhang,R.(2018),‘ThegrowthofrelativewealthandtheKellycriterion’,Journal
| of Bioeconomics |     | 20(1), 49–67. |     |     |     |     |
| --------------- | --- | ------------- | --- | --- | --- | --- |
Luenberger, D. G. (2011), A preference foundation for log mean–variance criteria in portfolio choice prob-
lems, in ‘The Kelly CapitalGrowthInvestmentCriterion: TheoryandPractice’,WorldScientific, pp.599–
618.
MacLean, L. C., Thorp, E. O., Zhao, Y. and Ziemba, W. T. (2011), Medium Term Simulations of The
Full Kelly and FractionalKelly InvestmentStrategies, in ‘The Kelly Capital GrowthInvestmentCriterion:
| Theory | and Practice’, | World | Scientific, |     | pp. 543–561. |     |
| ------ | -------------- | ----- | ----------- | --- | ------------ | --- |
MacLean,L.C., Thorp,E. O.andZiemba,W. T. (2010),‘Goodand badproperties ofthe Kelly criterion’,
| Risk 20(2), | 1.  |     |     |     |     |     |
| ----------- | --- | --- | --- | --- | --- | --- |
MacLean, L. C., Ziemba, W. T. and Blazenko, G. (1992), ‘Growth versus security in dynamic investment
| analysis’, | Management | Science | 38(11), |     | 1562–1585. |     |
| ---------- | ---------- | ------- | ------- | --- | ---------- | --- |
MacLean, L., Ziemba, W. T. and Blazenko, G. (2011), Growth versus security in dynamic investment
analysis, in ‘The Kelly Capital Growth Investment Criterion: Theory and Practice’, World Scientific,
pp. 331–354.
Maher, M. J. (1982), ‘Modelling association football scores’, Statistica Neerlandica 36(3), 109–118.
Markowitz,H. (1952), ‘Portfolio selection’, The Journal of Finance 7(1), 77–91.
Miljkovi´c, D., Gaji´c, L., Kovaˇcevi´c, A. and Konjovi´c, Z. (2010), The use of data mining for basketball
matches outcomes prediction, in ‘Intelligent Systems and Informatics (SISY), 2010 8th InternationalSym-
| posium | on’, IEEE, | pp. 309–312. |     |     |     |     |
| ------ | ---------- | ------------ | --- | --- | --- | --- |
Mulvey, J. M., Bilgili, M. and Vural, T. M. (2011), A dynamic portfolio of investment strategies: applying
capital growth with drawdown penalties, in ‘The Kelly Capital Growth Investment Criterion: Theory and
| Practice’, | World Scientific, |     | pp. 735–751. |     |     |     |
| ---------- | ----------------- | --- | ------------ | --- | --- | --- |
Noon, E., Knottenbelt, W. J. and Kuhn, D. (2013), ‘Kelly’s fractional staking updated for betting ex-
| changes’, | IMA Journal | of  | Management |     | Mathematics | 24(3), 283–299. |
| --------- | ----------- | --- | ---------- | --- | ----------- | --------------- |
O’Donoghue, B., Chu, E., Parikh, N. and Boyd, S. (2016), ‘SCS: Splitting conic solver, version 1.2.6’.
Peters, O. (2011a), ‘Optimal leverage from non-ergodicity’, Quantitative Finance 11(11), 1593–1602.
Peters, O. (2011b), ‘The time resolution of the st petersburg paradox’, Philosophical Transactions of the
Royal Society A: Mathematical, Physical and Engineering Sciences 369(1956),4913–4931.
Peters, O. (2019), ‘The ergodicity problem in economics’, Nature Physics 15(12), 1216–1221.
Peters, O. and Gell-Mann, M. (2016), ‘Evaluating gambles using dynamics’, Chaos: An Interdisciplinary
| Journal | of Nonlinear | Science | 26(2), | 023103. |     |     |
| ------- | ------------ | ------- | ------ | ------- | --- | --- |
Peterson,Z. (2017), ‘Kelly’s criterion in portfolio optimization: A decoupled problem’, arXiv:1710.00431.
Rue, H. and Salvesen, O. (2000), ‘Prediction and retrospective analysis of soccer matches in a league’,
Journal of the Royal Statistical Society: Series D (The Statistician) 49(3), 399–418.
21

Samuelson, P. A. (1971), ‘The “fallacy” of maximizing the geometric mean in long sequences of investing
or gambling’, Proceedings of the National Academy of sciences 68(10), 2493–2496.
Samuelson, P. A. (1975), Lifetime portfolio selection by dynamic stochastic programming, in ‘Stochastic
| Optimization | Models in Finance’, | Elsevier, | pp. 517–524. |     |
| ------------ | ------------------- | --------- | ------------ | --- |
Samuelson,P. A. (2011),Why we should not make mean log of wealth big though years to act are long, in
‘The Kelly Capital Growth Investment Criterion: Theory and Practice’, World Scientific, pp. 491–493.
Smoczynski, P. and Tomkins, D. (2010), ‘An explicit solution to the problem of optimizing the allocations
of a bettor’s wealth when wagering on horse races’, Mathematical Scientist 35(1).
Sun, Q. and Boyd, S. (2018), ‘Distributional Robust Kelly Gambling’, arXiv preprint arXiv:1812.10371 .
Thorp, E. O. (2008), The Kelly criterion in blackjack sports betting, and the stock market, in ‘Handbook
| of asset | and liability management’, | Elsevier, | pp. 385–428. |     |
| -------- | -------------------------- | --------- | ------------ | --- |
Thorp,E.O.(2011),UnderstandingtheKellycriterion,in‘TheKellyCapitalGrowthInvestmentCriterion:
| Theory | and Practice’, World | Scientific, | pp. 509–523. |     |
| ------ | -------------------- | ----------- | ------------ | --- |
Whitrow, C. (2007), ‘Algorithms for optimal allocation of bets on many simultaneous events’, Journal of
| the Royal | Statistical Society: | Series C (Applied | Statistics) | 56(5), 607–623. |
| --------- | -------------------- | ----------------- | ----------- | --------------- |
22
