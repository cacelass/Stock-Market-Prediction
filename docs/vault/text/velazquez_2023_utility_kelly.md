| Sports |        | Betting: |           | an  | application |        |     | of  | neural  | networks |
| ------ | ------ | -------- | --------- | --- | ----------- | ------ | --- | --- | ------- | -------- |
| and    | modern |          | portfolio |     |             | theory | to  | the | English | Premier  |
League
|     |     | Román | Alberto | Vélez | Jiménez |     | José | Manuel | Lecuanda | Ontiveros |
| --- | --- | ----- | ------- | ----- | ------- | --- | ---- | ------ | -------- | --------- |
3202 luJ 11  ]MP.nif-q[  1v70831.7032:viXra
Instituto Tecnológico Autónomo de México Centro de Enseñanza Técnica y Superior
|     |     |                     | Mexico | City      |             |               |      |                          | Mexico City |     |
| --- | --- | ------------------- | ------ | --------- | ----------- | ------------- | ---- | ------------------------ | ----------- | --- |
|     |     | roman.velez@itam.mx |        |           |             |               |      | manuel.lecuanda@cetys.mx |             |     |
|     |     |                     |        |           |             | Edgar Possani |      |                          |             |     |
|     |     |                     |        | Instituto | Tecnológico | Autónomo      |      | de México                |             |     |
|     |     |                     |        |           |             | Mexico        | City |                          |             |     |
epossani@itam.mx
Abstract
This paper presents a novel approach for optimizing betting strategies in sports gambling by
integrating Von Neumann-Morgenstern Expected Utility Theory, deep learning techniques,
and advanced formulations of the Kelly Criterion. By combining neural network models with
portfolio optimization, our method achieved remarkable profits of 135.8% relative to the
initial wealth during the latter half of the 20/21 season of the English Premier League. We
explore complete and restricted strategies, evaluating their performance, risk management,
and diversification. A deep neural network model is developed to forecast match outcomes,
addressing challenges such as limited variables. Our research provides valuable insights and
|     | practical | applications |     | in the field | of  | sports betting | and | predictive | modeling. |     |
| --- | --------- | ------------ | --- | ------------ | --- | -------------- | --- | ---------- | --------- | --- |
Keywords Decision Theory · Utility Theory · Neural Networks · Sports Prediction · Modern Portfolio
| Theory | · Numerical |     | Optimization |     |     |     |     |     |     |     |
| ------ | ----------- | --- | ------------ | --- | --- | --- | --- | --- | --- | --- |
1 Introduction
This study aims to address the question of which bets a rational gambler, considering their risk appetite,
should select in order to maximize expected utility. The concept of optimality is defined based on the Von
Neumann-Morgenstern Classical Utility Theory. We employ deep learning techniques to estimate event odds,
and subsequently employ the Sharpe Ratio and Kelly’s financial criteria to identify the optimal set of bets.
The primary objective of this study is to assess the performance of the Sharpe Ratio and the Kelly Criterion
within the context of real-world sports betting, specifically during the second half of the 2020-2021 season
of the English Premier League (EPL). Additionally, compare the impact of underlying assumptions on the
| aforementioned |        | criteria, | shedding | light | on their | significance. |     |     |     |     |
| -------------- | ------ | --------- | -------- | ----- | -------- | ------------- | --- | --- | --- | --- |
| 1.1            | Sports | Betting   |          |       |          |               |     |     |     |     |
Theanalysisofabetcanbeapproachedasadecisionproblemdefinedbythetuple(D,E,C,(⪰)).Withinour
mathematical framework, this decision tuple (D,E,C,(⪰)) encompasses fundamental elements for making
rational decisions within the realm of sports betting. The decision set D represents the available choices
or bets that a bettor can select. The events set E defines the potential outcomes or events associated with
these bets. The consequence set C encompasses the various outcomes or consequences that arise from each

event, denoted as c=c(d,e). The preference relation (⪰) captures the bettor’s subjective preferences and
enables comparisons between different bets based on personal criteria [1]. By defining and analyzing these
elements,ourapproachaimstoassistrationalgamblersinchoosingoptimalbetsthatmaximizetheirexpected
utility and align with their preferences [2]. Specifically, we seek the optimal bet d ∈D based on the bettor’s
∗
preferences (⪰). These preferences are contingent upon the consequences c∈C, which in this case include
| the odds | and probability | of the | event e∈E | [3]. |     |     |
| -------- | --------------- | ------ | --------- | ---- | --- | --- |
We denote ℓ as the percentage of the wealth wagered on an event e, hence ℓ represents the wager vector.
Consequently, the decision d signifies the act of placing a bet of ℓ on the events e∈E.
ℓ
1.1.1 Odds
Within the domain of sports betting, let W represent the initial wealth and W denote the wealth obtained
0 1
for placing a bet on event e but not taking in account the initial quantity W . In the event’s occurrence, the
0
outcome manifests as a gross profit of W +W , while in its non-occurrence, the bet is forfeited, resulting in a
|     |     |     |     | 1 0 |     |     |
| --- | --- | --- | --- | --- | --- | --- |
loss. The probabilities associated with these outcomes are denoted by p and 1−p respectively. It is assumed
| that all wagers | result | in a positive | return, | that is, | W >0. |     |
| --------------- | ------ | ------------- | ------- | -------- | ----- | --- |
1
On the other hand, the odds o are defined as the ratio between the gross profit and the initial wealth, i.e.
o =(W +W )/W =1+W /W . It is assumed that the odds and probabilities of the events are fixed over
| 1   | 0 0 | 1   | 0   |     |     |     |
| --- | --- | --- | --- | --- | --- | --- |
time.
1.1.2 Returns
Formally, the net return ϱ from betting $1 on event e is the random variable ϱ = o−1 with probability
p and ϱ = −1 with probability 1−p. In the case where there are m events, it is defined as the random
vector ϱ, where the i-th entry is the random variable ϱ i . To facilitate notation, we introduce the odds vector
o :=(o ,o ,...,o )′, representing the individual odds per event. Similarly, we define the probability vector
| 1   | 2 m |     |     |     |     |     |
| --- | --- | --- | --- | --- | --- | --- |
p in the same manner. Additionally, we denote the diagonal matrix of odds as D :=diag(o ,o ,...,o ).
o 1 2 m
|     |     |     | i.e. ϱ=D | o m−1, | m∼multinomial(1;p). | (1) |
| --- | --- | --- | -------- | ------ | ------------------- | --- |
Likewise,thetotalreturnR(ℓ)ofonehundredpercentoftheinitialwealthforbettingℓ percentofthewealth
i
to the event e is equal to the initial wealth plus the random gains or consequences [4]. In mathematical
i
notation,
m
|     |     |     |     |         | X =1+ℓ′ϱ. |     |
| --- | --- | --- | --- | ------- | --------- | --- |
|     |     |     |     | R(ℓ)=1+ | ℓ ϱ       | (2) |
i i
i=1
The analysis assumes certain conditions regarding the nature of the betting system. Specifically, it assumes
the absence of short selling and borrowing, and assumes that money is infinitely divisible with no minimum
bet requirement. These assumptions can be summarized as follows : First, it is implied that the wager amount
ℓ for each event i is non-negative (ℓ ≥ 0) for all i. Second, the assumption is made that the total wager
| i   |     |     | i   | Pmℓ |     |     |
| --- | --- | --- | --- | --- | --- | --- |
across all events satisfies the constraint ≤ 1. Lastly, the last two assumptions state that the wager
|          |                |              |        | i i |              |     |
| -------- | -------------- | ------------ | ------ | --- | ------------ | --- |
| amount ℓ | for each event | i is bounded | within | the | range [0,1]. |     |
i
| 1.1.3 Betting | Market |     |     |     |     |     |
| ------------- | ------ | --- | --- | --- | --- | --- |
By definition, for a bet to be fair one would expect the net return to be zero, i.e. E[ϱ] = 0. The above
happens if and only if o =1/p. But, the odds of a bookmaker are always of the form Pm1/o =1+tt [5],
i i
where the tt is known as the commission (commonly known as track take) that a casino charges. Therefore
tt > 0. However, since the betting market is a non-efficient market [6], one can find odds o of different
casinos such that tt ≤ 0. When the market commission is negative, arbitrage is obtained1 . The strategy
|     |     |     |     | ℓ(A) :=o−1/ | P o−1, |     |
| --- | --- | --- | --- | ----------- | ------ | --- |
that exploits this phenomenon is of the form since fixing the event e i the total return
|          |     |        |     | i   | i j j |     |
| -------- | --- | ------ | --- | --- | ----- | --- |
| )=1+ℓ(A) |     | Pmℓ(A) |     |     |       |     |
R(ℓ o i − =1/(1+tt), ∀e i ∈E. It will be shown below, that, this strategy matches
| A   | i   | j j |     |     |     |     |
| --- | --- | --- | --- | --- | --- | --- |
the vector of strategies found by the Sharpe Ratio Criterion for non-efficient markets.
1. Byarbitrage,itismeanthatthereisapriceadvantagebetweenbookmakerssuchthat,regardlessoftheoutcome,
| a fixed strategy | always | makes money. |     |     |     |     |
| ---------------- | ------ | ------------ | --- | --- | --- | --- |
2

1.2 Uncertainty
This section provides a compilation of key findings from Frequentist Statistical Inference and Information
Theory, which serve as justifications for the methods employed in this research.
| 1.2.1 Information |     | Theory |     |     |     |     |     |     |     |
| ----------------- | --- | ------ | --- | --- | --- | --- | --- | --- | --- |
In information theory, the concept of entropy is introduced to quantify the uncertainty associated with a
phenomenon represented by the random variable X. Entropy, denoted as H(X), is defined as H(X) :=
R
−E [log(X)]=− X logdF(x), where the random variable X follows a distribution characterized by F [7].
F
In other words, we express X as X ∼ F. It is worth noting that the density function f is related to the
distribution function F through the expression f(x) = d F(x). The entropy tends to approach 0+ when
dx
uncertainty is low and approaches infinity in the presence of high uncertainty. Cross-entropy, denoted as
H(F,G):=−E
F [log(g(X))],quantifiesthedifferencebetweendistributionsF andGforthesamephenomenon.
Furthermore, the Kullback-Leibler Divergence (KL-Divergence) [8] provides a means to estimate the disparity
| between | distributions | F and | G, which | is given by |                   |     |     |     |     |
| ------- | ------------- | ----- | -------- | ----------- | ----------------- | --- | --- | --- | --- |
|         |               |       |          | D (F||G):=E | [log(f(X)/g(X))]. |     |     |     | (3) |
|         |               |       |          | KL          | F                 |     |     |     |     |
Two important properties of the KL-Divergence are its direct relationship to cross-entropy and its equivalence
to the minimization of KL-Divergence when maximizing the likelihood of a random sample. This equiva-
|     |     |     |     |     | n           | o   |     | n   | o   |
| --- | --- | --- | --- | --- | ----------- | --- | --- | --- | --- |
|     |     |     |     |     | 1 Pnlog(f(x |     |     | E   |     |
lence is demonstrated through max{L(θ;x)} = max ;θ)) = max Fˆ [log(f(x ;θ))] =
|            |            |     |        |            | n j | j   |     | emp | j   |
| ---------- | ---------- | --- | ------ | ---------- | --- | --- | --- | --- | --- |
| min{H(Fˆ   | ,F)}=min{D |     | (Fˆ    | ||F)} [9]. |     |     |     |     |     |
|            | emp        |     | KL emp |            |     |     |     |     |     |
| 1.2.2 Deep | Learning   |     |        |            |     |     |     |     |     |
In the realm of event prediction, deep learning methods have gained prominence due to their effectiveness
in nonlinear scenarios. They excel in identifying relationships between covariates and exhibit flexibility in
optimizing objective functions to address diverse requirements for the same phenomenon [9]. For instance,
optimizing the KL-Divergence for observed and predicted data is a valuable tool employed to estimate the
| odds of EPL | matches | in the | study. |     |     |     |     |     |     |
| ----------- | ------- | ------ | ------ | --- | --- | --- | --- | --- | --- |
With this approach, it becomes possible to make more informed wagers with bookmakers. However, to
complete the process, it is essential to determine the specific events to bet on and the corresponding wager
allocation based not only on the probabilities estimated but also on the market odds.
| 1.3 Utility | Theory |     |     |     |     |     |     |     |     |
| ----------- | ------ | --- | --- | --- | --- | --- | --- | --- | --- |
In order to avoid contradictions and paradoxes associated with the moral value given to money, this study
adopts the Von Neumann-Morgenstern Utility Axioms [10] as the basis for its methodology. Leveraging this
theory offers several notable advantages, including the recognition that the nominal value of money differs
from its moral value, as well as the establishment of a clear correspondence between qualitative preferences
| and quantitative | utilities | in  | the context | of gambling. |     |     |     |     |     |
| ---------------- | --------- | --- | ----------- | ------------ | --- | --- | --- | --- | --- |
(Ω,F,P),
Consider a probability space where Ω represents the sample space, F denotes the associated sigma
algebra, and P is the probability measure. Within this context, let X be a random variable that follows a
distribution characterized by F, and takes on values x belonging to the set X. The probability distribution F
is referred to as a "lottery" over the set X. The objective is to establish preference relations (⪰) over the set
of lotteries, denoted by L ={F|F is a probability distribution over X} [10]. In essence, making a decision
d∈D to choose a lottery F ∈L is tantamount to studying D itself, given the fixed probabilities. Relaxing
the assumption of fixed probabilities would transform the gambling problem into a Bayesian framework [2].
As previously mentioned, the moral value of money differs from its nominal value [11] [12]. To capture this
distinction, the moral value associated with a monetary outcome x is modeled using a Bernoulli Utility
Function u:X →R. Similarly, to quantify the utility of a lottery F, a Von Neumann-Morgenstern Utility
→Risemployed.AccordingtotheExpectedUtilityTheorem[10],theutilityfunctionalcan
| FunctionalU | :X  |     |     |     |     |     |     |     |     |
| ----------- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
|             |     | R   | =E  |     |     |     |     |     |     |
be expressed as U(F)= udF [u(X)]. Additionally, it follows that U(F )≥U(F ) ⇐⇒ F ⪰F
|     |     |     | X   | F   |     |     | X   | Y   | X Y |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
[10].Consequently,agambler’spreferencescanbequantifiedthroughtheutilityfunctionu,whichisdetermined
| by the individual’s |     | risk profile. |     |     |     |     |     |     |     |
| ------------------- | --- | ------------- | --- | --- | --- | --- | --- | --- | --- |
3

| 1.3.1 | Utility | Functions |     |     |     |     |     |     |     |
| ----- | ------- | --------- | --- | --- | --- | --- | --- | --- | --- |
In economic practice, the utility function u is commonly assumed to be an increasing function that exhibits
|     |     |     |     |     |     |     | u′(x) | u′′(x) |     |
| --- | --- | --- | --- | --- | --- | --- | ----- | ------ | --- |
decreasing marginal rates of substitution. This implies that > 0 and < 0 for x ∈ X. Such
assumptionscapturethenotionthatindividualswithhigherwealthtendtoexhibitlowerlevelsofriskaversion
[13].
Modern Portfolio Theory, pioneered by Harry Markowitz, suppose a quadratic utility function, where u(x) is
a polynomial of degree two, given by u(x)=β +β x+β x2 [14]. Consequently, the utility of a lottery can
|     |           |     |        |       | 0      | 1 2                    |     |     |     |
| --- | --------- | --- | ------ | ----- | ------ | ---------------------- | --- | --- | --- |
| be  | expressed | as: |        |       |        |                        |     |     |     |
|     |           |     | U(F)=E |       | E[X]+β | (Var(X)+E[X]2)=W(µ,σ). |     |     |     |
|     |           |     |        | [X]=β | +β     |                        |     |     | (4) |
|     |           |     | F      |       | 0 1    | 2                      |     |     |     |
Here, W denotes a utility function that depends on the mean µ and variance σ2 of the random variable X.
Thus, the utility of a lottery can be fully characterized by its mean and variance. In fact, F ⪰ F ⇐⇒
1 2
W(µ 1 ,σ 1 )≥W(µ 2 ,σ 2 ). To align with the principle that greater wealth is always preferred, the function W
must be monotonically increasing in µ, while also being monotonically decreasing in σ. In other words, for
the same expected return, individuals with risk-averse preferences prefer lotteries with lower variance.
On another note, Daniel Bernoulli argued in his work "Exposition of a New Theory of the Measurement of
Risk" that the change in utility experienced by an individual is inversely proportional to their wealth [12].
Consequently, Bernoulli suggested that utility functions follow a logarithmic form:
1
|     |     |     |     | u′(x)= | =⇒  | u(x)=log(x)+C. |     |     | (5) |
| --- | --- | --- | --- | ------ | --- | -------------- | --- | --- | --- |
x
Once the utility functions have been characterized and the probabilities of the events have been estimated,
the objective is to identify the lottery that maximizes expected utility in order to determine the optimal bet.
| 2   | Betting | Strategies |     |     |     |     |     |     |     |
| --- | ------- | ---------- | --- | --- | --- | --- | --- | --- | --- |
In this section, we address the problem of determining the best strategy for a set of r random rewards within
| the | betting | system described | previously. |     |     |     |     |     |     |
| --- | ------- | ---------------- | ----------- | --- | --- | --- | --- | --- | --- |
| 2.1 | Sharpe  | Ratio            |             |     |     |     |     |     |     |
Undertheassumption(4)thatarationalgambler’sutilityfollowsaquadraticform,theobjectiveistoidentify
Pr Prℓ
the best strategy in the universe Ψ = {ψ = (µ,σ)| ℓ k = 1} [14]. Here, µ = k µ k represents the
k=1 k
return of the portfolio, and σ2 =ℓ′Σℓ denotes the portfolio’s variance. The covariance matrix Σ captures the
covariances between the r random rewards, while µ =E[ϱ ] represents the expected value of bet k.
|     |     |     |     |     |     | k k |     |     |     |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
A rational strategy aims to minimize the portfolio variance while maintaining a specified expected return
level µ . Such a strategy ℓ can be obtained by solving the following optimization problem:
|     | ∗   |     | ∗   |     |     |     |     |     |     |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
r
X
|     |     |     | argmin{ℓ′Σℓ} |     | subject | to ℓ′µ=µ | ,   | ℓ =1. | (6) |
| --- | --- | --- | ------------ | --- | ------- | -------- | --- | ----- | --- |
∗ k
ℓ≥0
k
In the context of sports gambling, where simultaneous bets are placed, the portfolio return is given by
(cid:0) diag(p)−pp′(cid:1)
µ=D p−1, and the covariance matrix is Σ=D D , as shown in equation (1). In the case
|     | o   |     |     |     |     | o   |     | o   |     |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
of simultaneous bets, Σ becomes a block diagonal matrix, denoted as Σ=diag(Σ 1 ,Σ 2 ,...,Σ r ).
The set of optimal portfolios with minimum variance, for all possible return levels, is referred to as the
Efficient Frontier [15]. To identify the best portfolio within this optimal set, the Sharpe Ratio was used,
which is defined as the ratio between the difference of the portfolio return and the risk-free rate R , and
f
p
the standard deviation of the portfolio [16]. The Sharpe Ratio is given by:S(ℓ) := (ℓ′µ−R )/ ℓ′Σℓ. To
f
facilitate the optimization process, it is beneficial to transform the Sharpe Ratio problem into a convex
optimization problem by introducing an additional dimension. This transformation helps avoid issues related
to non-convexity and local optima [17]. It is introduced a change of variable y = κℓ, assuming a feasible
solution exists such that ℓ′µ>R , and fix a scalar κ>0 such that (µ−R 1)′y =1. The resulting convex
|              |     |         |                   | f       |               |       |         | f        |     |
| ------------ | --- | ------- | ----------------- | ------- | ------------- | ----- | ------- | -------- | --- |
| optimization |     | problem | in r+1 dimensions |         | is as follows | [17]: |         |          |     |
|              |     |         |                   |         |               |       | (cid:0) | (cid:1)′ |     |
|              |     |         |                   |         |               |       | µ−R     | 1 y =1   |     |
|              |     |         |                   | (cid:8) | (cid:9)       |       | f       |          |     |
|              |     |         | argmin            | y′Σy    | subject       | to    | Pr      | .        | (7) |
y k =κ
|     |     |     |     | y≥0 |     |     | k   |     |     |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
κ>0
4

As mentioned in Section 1.1.3, in a sports betting market where the commission tt is negative and under the
strategy ℓ , the gross return R(ℓ )>1. The Sharpe Criterion helps identify such market inconsistencies by
|     | A   |     |     | A   |     |     |     |     |     |     |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
converging on the optimal strategy ℓ . This occurs because E[R(ℓ )] = E[1+ℓ′ ϱ] = 1+ℓ′ (Dop−1) =
|     |     |     |     |     | A     |     | A   | A   | A   |     |
| --- | --- | --- | --- | --- | ----- | --- | --- | --- | --- | --- |
|     |     |     |     |     | ))=ℓ′ |     | =ℓ′ |     |     |     |
1/(1+tt)>1. Furthermore, Var(R(ℓ Var(D m−1)ℓ (D (diag(p)−pp′)D )ℓ =0. Thus, the
|     |     |     |     |     | A A | o A | A o |     | o A |     |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
optimal strategy under quadratic utilities and arbitrage is ℓ . This is due to the fact that the Sharpe Ratio is
A
positively infinite, as the numerator is positive and the denominator is zero, assuming the risk-free asset is
| zero, which | is  | reasonable | for | 90-minutes | bets. |     |     |     |     |     |
| ----------- | --- | ---------- | --- | ---------- | ----- | --- | --- | --- | --- | --- |
In summary, assuming quadratic utilities, the mean and variance of the returns R k alone provide both
necessary and sufficient information to determine the optimal market portfolio that maximizes the Sharpe
Ratio Criterion, which is a crucial aspect discussed in this section. It is important to highlight that this
criterion exploits arbitrage opportunities, enabling strategies with no risk at all. Furthermore, the allocation
between the portfolio and the risk-free asset R can range from 0% to 100% of the total wealth, depending
f
on the individual’s risk tolerance. However, it is important to note that, when investing the entire budget in
such a portfolio, the probability of ruin becomes positive which is a downside of this model.
| 2.2 Kelly | Criterion |     |     |     |     |     |     |     |     |     |
| --------- | --------- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
The Kelly Criterion is a strategy aimed at maximizing long-term wealth by effectively balancing the potential
for large returns with the risk of losses [18]. The formula for determining the optimal strategy, denoted as ℓ ∗ ,
| is derived | as follows. |           |     |       |           |     |     |     |     |     |
| ---------- | ----------- | --------- | --- | ----- | --------- | --- | --- | --- | --- | --- |
| 2.2.1      | Classical   | Bivariate |     | Kelly | Criterion |     |     |     |     |     |
}n,
Consider a sequence of random rewards {R and let W denote the final wealth of an individual who
|     |     |     |     |     | j j | n   |     |     |     |     |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
reinvests their returns according to a fixed strategy ℓ. At time n, the individual’s wealth is given by
QnR
W n =W 0 j (ℓ),whereW 0 representstheinitialwealth.BydefiningG n :=W n /W 0 andtakinglogarithms,
j
obtain the random walk expression G = Pnlog(R (ℓ)), which exhibits a drift term equal to the expected
|     |     |     |     |     | n j | j   |     |     |     |     |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
value E[logR (ℓ)]. In the other side, if S is the number of victories at time n then S ∼ binomial(n,p).
|        | j             |     |               |     | n                       |        |            |     | n   |     |
| ------ | ------------- | --- | ------------- | --- | ----------------------- | ------ | ---------- | --- | --- | --- |
| Hence, | the following |     | relationship: |     |                         |        |            |     |     |     |
|        |               |     |               | W   | =(1+(o−1)ℓ)Sn(1−ℓ)n−SnW |        | ,          |     |     |     |
|        |               |     |               |     | n                       |        | 0          |     |     |     |
|        |               |     |               |     | | {z                    | }| {z  | }          |     |     |     |
|        |               |     |               |     | Winnings                | Losses |            |     |     |     |
|        |               |     | ⇐⇒            | G   | =S log(1+(o−1)ℓ)+(n−S   |        | )log(1−ℓ). |     |     |     |
|        |               |     |               |     | n n                     |        | n          |     |     |     |
Since G is a sum of independent and identically distributed (i.i.d.) random variables log(R (ℓ)), according
|            | n   |          |         |     |       |     |     |     | j   |     |
| ---------- | --- | -------- | ------- | --- | ----- | --- | --- | --- | --- | --- |
| to Borel’s | Law | of Large | Numbers |     | [19], |     |     |     |     |     |
1
lim G (ℓ)=plog(1+(o−1)ℓ)+(1−p)log(1−ℓ), with probability 1. (8)
n
n→∞n
The expression (8) denoted as to G(ℓ) is defined as the wealth log-growth rate by John Kelly [20]. Since G is a
function of the strategy ℓ, taking the derivative of G with respect to ℓ eads us to the optimal solution. Thus,
op−1
G′(ℓ
|     |     |     |     |     | ∗ )=0 | ⇐⇒ ℓ ∗ = | .   |     |     | (9) |
| --- | --- | --- | --- | --- | ----- | -------- | --- | --- | --- | --- |
o−1
Recalling that in fair gambling (1.1.3), the odds of the event e∈E are the reciprocal of the probabilities of
this events. However, if 1/o =p˜̸=p, hence ℓ =(p−p˜)/(1−p˜). Rearranging terms, it is obtained,
∗
(cid:18) p−p˜ (cid:19) (cid:18) p−p˜ (cid:19) (cid:18) p (cid:19) (cid:18) 1−p (cid:19)
G(ℓ ∗ )=plog 1+(o−1) +(1−p)log 1− =plog +(1−p)log =D KL (p||p˜).
|     |     |     | 1−p˜ |     |     | 1−p˜ | p˜  |     | 1−p˜ |     |
| --- | --- | --- | ---- | --- | --- | ---- | --- | --- | ---- | --- |
(10)
Thus, the maximum log-growth is equal to the KL-Divergence (3). Therefore, the greater the disparity
between the odds and the actual probability observed by the bettor, the greater the competitive advantage.
2.2.2 Properties
TheKellyCriterionpossessesseveralnoteworthypropertiesthatcontributetoitssignificanceandeffectiveness
| in optimizing | long-term |     | wealth | accumulation. |     |     |     |     |     |     |
| ------------- | --------- | --- | ------ | ------------- | --- | --- | --- | --- | --- | --- |
Firstly, the log-growth rate G(ℓ) associated with the Kelly Criterion exhibits a unique optimal strategy,
as established by Eduard Thorp in his paper "Optimal gambling systems for favorable games" [21].There
5

exists a critical threshold ℓ >ℓ , where ℓ represents the Kelly Criterion strategy, such that G(ℓ) transitions
|     |     |     | c   | ∗   | ∗   |     |     |     |     |     |     |     |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
from positive to negative, reaching a value of zero. This property remarks emphasizes the distinct nature of
different strategies in relation to their alignment with this critical threshold ℓ .
c
Thorp’s research [21] also underscores the significant impact of the chosen strategy on capital growth. When
G(ℓ)>0, the wealth W n grows infinitely with probability 1, highlighting the potential for substantial wealth
accumulation. Conversely, for G(ℓ) < 0, W converges to zero over time. In the case where G(ℓ) = 0, the
n
wealth exhibits interesting behavior, with the upper limit limsupW tending to infinity and the lower limit
n
liminfW approaching zero as the investment horizon extends indefinitely. These findings demonstrate the
n
sensitivityofcapitalgrowthtothechosenstrategyanditsprofoundinfluenceonlong-termfinancialoutcomes.
Additionally, the superiority of the Kelly Criterion strategy ℓ ∗ over alternative strategies ℓ is established
by Breiman [22]. Irrespective of the specific alternative strategy employed, portfolios adhering to the Kelly
Criterion consistently outperform other strategies with probability one in terms of wealth accumulation. As
the investment horizon extends indefinitely, the wealth W (ℓ) of a portfolio following the Kelly Criterion
n
experiences infinite growth relative to the wealth W (ℓ) of portfolios employing alternative strategies. That is
n
to say limW n (ℓ ∗ )/W n (ℓ)=∞ when n→∞, with probability 1. This highlights the remarkable advantage of
| the Kelly | Criterion | in  | maximizing | long-term |     | wealth accumulation. |     |     |     |     |     |     |
| --------- | --------- | --- | ---------- | --------- | --- | -------------------- | --- | --- | --- | --- | --- | --- |
The properties of the Kelly Criterion underscore its significance and effectiveness in optimizing long-term
wealth accumulation. The distinct nature of strategies in relation to the critical threshold, the sensitivity
of capital growth to the chosen strategy, and the superior performance of the Kelly Criterion strategy over
alternatives all contribute to its importance. By aligning with the Kelly Criterion, investors can enhance
their wealth accumulation potential, leading to more favorable financial outcomes in the long run.
| 2.2.3 | Multivariate |     | Kelly | Criterion |     |     |     |     |     |     |     |     |
| ----- | ------------ | --- | ----- | --------- | --- | --- | --- | --- | --- | --- | --- | --- |
Expanding Kelly’s Criterion to encompass multivariate bets, where there are m possible events associated
with the same phenomenon, when event e occurs the raw return is denoted as R(e ;ℓ)=1+o ℓ − Pmℓ ,
|         |            |     |        |               | i             |     |     |      |        | i   | i i | j j |
| ------- | ---------- | --- | ------ | ------------- | ------------- | --- | --- | ---- | ------ | --- | --- | --- |
| where ℓ | represents | the | vector | of strategies | corresponding |     | to  | each | event. |     |     |     |
PmS
Considering S as the number of occurrences of the i-th outcome where =n, then the wealth at trail
|     | i   |     |          |     |     |            |     |     | j   | j   |     |     |
| --- | --- | --- | -------- | --- | --- | ---------- | --- | --- | --- | --- | --- | --- |
|     |     |     | (cid:16) |     |     | (cid:17)Si |     |     |     |     |     |     |
|     |     |     | Qm       |     | Pmℓ |            |     |     |     |     |     |     |
n is given by W (ℓ)= 1+o ℓ − W . By taking logarithms and considering the limit as n
|            |           | n   | i          | i    | i j         | j 0 |          |       |             |     |     |     |
| ---------- | --------- | --- | ---------- | ---- | ----------- | --- | -------- | ----- | ----------- | --- | --- | --- |
| approaches | infinity, | the | log-growth | rate | is obtained | as  | followed | [23]: |             |     |     |     |
|            |           |     |            |      |            |     |          |      |             |     |     |     |
|            |           |     |            | m    |             |     | m        |       |             |     |     |     |
|            |           |     |            | X    |             |     | X        |       |             |     |     |     |
|            |           |     | G(ℓ)=      | p    | log1+o     | ℓ − | ℓ j,    | with  | probability | 1.  |     |     |
|            |           |     |            |      | i           | i i |          |       |             |     |     |     |
|            |           |     |            | i=1  |             |     | j=1      |       |             |     |     |     |
The formulation of the Multivariate Kelly Criterion in a matrix-based representation constitutes an original
contribution. By introducing the probability vector p∈[0,1]m as the vector of probabilities associated with
each event and the consequences matrix W =[w |w |...|w ], where w =o eˆ and eˆ is the j-th canonical
|     |     |     |     |     |     | 1 2 | m   |     | j j | j j |     |     |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
vector, the problem of determining the Multivariate Kelly Criterion can be cast. The objective is to maximize
the expression
|     |     |     | (     |        |     | !)  |         |     |       |      |     |      |
| --- | --- | --- | ----- | ------ | --- | --- | ------- | --- | ----- | ---- | --- | ---- |
|     |     |     |       |        |     | m   |         |     | m     |      |     |      |
|     |     |     | p′log | 1+W′ℓ− |     | X   |         |     | X     |      |     |      |
|     |     | máx |       |        |     | ℓ 1 | subject | to  | ℓ ≤1, | ℓ≥0. |     | (11) |
|     |     |     |       |        |     | i   |         |     | i     |      |     |      |
|     |     |     |       |        |     | i=1 |         |     | i=1   |      |     |      |
Importantly, the optimization problem associated with the Multivariate Kelly Criterion exhibits a concave
structure,enablingitssolutionthroughconvexoptimizationalgorithmslikeSuccessiveQuadraticProgramming
(SQP) [24]. While Smoczynski has proposed an algorithm for determining ℓ in his work [23], a closed-form
∗
solution is not available. The formulation of this criterion in matrix form significantly contributes to a deeper
comprehension of its characteristics. By focusing on the functional form of the log growth and obtaining
analytical gradients, we can effectively maximize the criterion function. Furthermore, this matrix-based
approach facilitates practical implementation by eliminating the need for iterative loops and relying solely on
linear algebraic operations. As a result, this formulation not only enhances theoretical understanding but also
provides valuable insights for the efficient application of the Multivariate Kelly Criterion.
6

| 2.2.4 | Multivariate |     |     | and Simultaneous |     | Kelly | Criterion |     |     |     |     |     |
| ----- | ------------ | --- | --- | ---------------- | --- | ----- | --------- | --- | --- | --- | --- | --- |
In the most general case, the multivariate criterion has been extended to incorporate simultaneous random
rewards. This extension represents a novel development in the field. In this scenario, a set of r independent
randoŚm rewards occurs simultaneously, each with m possible events. The probability space is defined as
|     |     |     |     |     |     | Prm | k   |     | Qrm |     |     |     |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
Ω= rΩ , resulting in a total of M = events and N = possibilities. The strategy vector is
|     | k   | k   |     |     |     | k k |     |     | k   | k   |     |     |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
defined as the concatenation of the betting vectors of the r random rewards, denoted as ℓ=(ℓ ,ℓ ,...,ℓ )′ ∈
1 2 r
RM. Similarly, the decimal odds vector is represented as and the net returns vector as ϱ. The overall raw
o
return of the strategy, denoted as R(ℓ), can be expressed as R(ℓ) = 1+ℓ′ϱ. The matrix of consequences,
∈RM×N,
denoted as W represents the profit possibilities, with each column corresponding to a specific profit
| outcome |     | ω =ω | for | each one of | the sample | spaces      | Ω   | ⊆Ω.  |     |             |     |     |
| ------- | --- | ---- | --- | ----------- | ---------- | ----------- | --- | ---- | --- | ----------- | --- | --- |
|         |     | jk   | j   |             |            |             | k   |      |     |             |     |     |
|         |     |      |     | i.e. w =D   | (eˆ        | ,eˆ ,...,eˆ | )′, | j ∈ω | ,∀k | =1,2,...,M. |     |     |
|         |     |      |     | j           | o          | j1 j2       | jr  | k    | j   |             |     |     |
Since the outcomes of each bet are assumed to be independent, the probability vector is given by
|     |     |     |     |             |     | "            | r    | #   | r   |      |     |      |
| --- | --- | --- | --- | ----------- | --- | ------------ | ---- | --- | --- | ---- | --- | ---- |
|     |     |     |     |             |     |              | \    |     | Y h | i    |     |      |
|     |     |     |     | p =P(cid:2) | ϱ(ω | ) (cid:3) =P | ϱ (ω | ) = | P ϱ | (ω ) | .   | (12) |
|     |     |     |     |             |     | i            |      | i,k |     | i,k  |     |      |
|     |     |     |     | i           |     |              | k    |     |     | k    |     |      |
|     |     |     |     |             |     |              | k    |     | k   |      |     |      |
Consequently, the Multivariate and Simultaneous Kelly Criterion is formulated as the optimization problem:
|     |     |     |     | (            |     |     | !)  |         |     |       |      |      |
| --- | --- | --- | --- | ------------ | --- | --- | --- | ------- | --- | ----- | ---- | ---- |
|     |     |     |     |              |     | M   |     |         |     | M     |      |      |
|     |     |     |     | p′log 1+W′ℓ− |     | X   |     |         |     | X     |      |      |
|     |     |     | máx |              |     | ℓ   | 1   | subject | to  | ℓ ≤1, | ℓ≥0. | (13) |
|     |     |     |     |              |     |     | i   |         |     | i     |      |      |
|     |     |     |     |              |     | i=1 |     |         |     | i=1   |      |      |
The extension of the Multivariate Kelly Criterion to incorporate simultaneous and multiple random rewards
presents significant advantages andopportunitiesfor optimizingdecision-makinginintricatebetting scenarios.
As previously discussed in the context of the Multiple Kelly Criterion, this expanded framework offers a
distinct advantage by enabling analytical and programmatically efficient implementation. By leveraging the
functional form of the criterion, decision-makers can employ a numerical approach that is both robust and
| stable | within | the | realm | of matrix | algebra. |     |     |     |     |     |     |     |
| ------ | ------ | --- | ----- | --------- | -------- | --- | --- | --- | --- | --- | --- | --- |
The aforementioned properties of the Kelly Criterion highlight its resilience and competitive edge in the
pursuit of long-term wealth accumulation. The existence of a distinctive optimal strategy, coupled with the
profound influence of strategy selection on capital growth, solidifies the Criterion’s efficacy and prominence
within the realm of financial decision-making. Building upon these foundational principles, we can now delve
into a real-world application that pits the Kelly Criterion against the Sharpe Criterion : betting in the
English Premier League. This practical demonstration will further illuminate the practical implications and
comparative performance of these two criteria in a tangible and relevant context.
3 Results
This section presents the optimal betting portfolios for the second part of the 2020/2021 season of the English
Premier League. These portfolios are derived using the Sharpe Ratio Criterion and the Kelly Criterion
based on odds estimated by deep learning models. For each criterion, two types of strategies were examined:
unrestricted strategies and restricted strategies. The former allows for betting on all possible events of each
match, while the latter imposes limitations on the number of events that can be bet upon.
It is worth noting that excessive betting can lead to a negative log-growth rate G(ℓ)<0, resulting in the
wealthtendingtowardszero,asmentionedinthefirstpropertyoftheKellyCriterion[21].However,according
to the findings of E. Thorp stated at 2.2.2, this negative impact occurs after reaching the optimal point.
Therefore,itispreferabletounderestimatethebetsratherthanoverestimatethem.Thisrationaleunderscores
| the | inclusion  | of  | fractional | bets in | the strategies. |     |     |     |     |     |     |     |
| --- | ---------- | --- | ---------- | ------- | --------------- | --- | --- | --- | --- | --- | --- | --- |
| 3.1 | Predictive |     | Model      |         |                 |     |     |     |     |     |     |     |
The predictive model was constructed based on data obtained from three distinct public sources. Firstly, EA
Sports’ ratings [25] were utilized to assess the overall quality, offense, midfield, and defense of teams on a
weekly basis. Secondly, team statistics were collected from Understats [26]. Lastly, match odds from multiple
bookmakers, obtained through Football Data U.K.. [27], were integrated into the model.
7

3.1.1 Data
The dataset encompassed the period from the 2014/2015 season to the 2020/2021 season. To ensure the
reliability of the analysis, data from the initial week of each season was excluded. These initial weeks were
deemed less informative due to ongoing team rebuilding during the summer transfer market, introducing
substantial uncertainty in team performance.
The final dataset comprised a total of 2,660 games, which were divided into three distinct groups: training
(2014/2015 to 2019/2020 seasons), validation (first half of the 2020/2021 season), and test (second half of
the 2020/2021 season). Temporal variables were aggregated using weighted maximum likelihood, employing
an exponential decay rate of 0.1. This particular value was suggested by the Dixon-Coles analysis [28]
and effectively captured the diminishing impact of historical data as time progressed. Moreover, the model
considered variables for both home and visiting teams, encompassing various aspects of team performance
(refer to the appendix for detailed variable information).
As an additional input to the model, the final odds from Pinnacle Sports [29], a reputable bookmaker, were
incorporated. This incorporation was motivated by the by the work of Surowiecki, which recognize that
market information holds predictive power in estimating potential events [30]. By integrating these odds, the
model could effectively leverage market insights to enhance its predictive capabilities.
3.1.2 Model Selection
To determine the variables with the highest predictive power, lasso-shrinkage techniques were employed for a
multinomial regression analysis [31]. The use of variable selection was motivated by the relatively limited
size of the dataset compared to the number of parameters in the neural network, which increased the risk of
overfitting.
By employing the lasso technique, a subset of variables with the most significant predictive impact was
identified. The multinomial regression model trained on this reduced set of variables achieved a predictive
accuracy of 41.76% and a cross-entropy value of 1.34. In contrast, when trained on the complete set of
variables, the model achieved an accuracy of 51.76% and a cross-entropy value of 1.22. It is important to
note that the coefficients of the multinomial regression model were not easily interpretable, and the accuracy
was significantly reduced by 19.3% compared to the original model, while the entropy was 9.8% higher.
Considering these findings, it was determined that utilizing all variables in the subsequent deep learning
models would be more beneficial. This decision was influenced by the understanding that deep learning
models have the capability to effectively capture complex relationships and patterns present in the data, even
if certain variables may have less intuitive interpretations.
Figure 1 – Graphs illustrating the decay of weights in the lasso penalization models for the Home and Away
outcome. The bold lines correspond to variables whose absolute coefficients exceed one standard deviation
of all coefficient values. Detailed information on the specific variables and their associated numbers can be
found in the appendix.
8

A training set consisting of 2,200 observations was obtained, while the number of parameters to estimate was
2,700, given the 30×30×3 dimensions. Consequently, regularization was necessary to address the challenge
| of having more | variables | than | observations. |     |     |     |     |     |     |
| -------------- | --------- | ---- | ------------- | --- | --- | --- | --- | --- | --- |
Furthermore,certainhyperparameterswerefixedacrossalldeeplearningmodelswithdifferentregularizations
using the framework described at [9] [32]. These fixed hyperparameters included the architecture design,
where a funnel architecture was employed, progressing from a higher number of neurons to a lower number as
the number of hidden layers increased. The random seed and kernel initializer were also standardized, using
He-Normal for hidden layers and Glorot-Normal for the output layer [32]. The number of hidden layers was
set to three, and for models incorporating batch normalization regularization, the number of hidden layers
became a hyperparameter. Additionally, the NAdAM learning algorithm [33] was utilized consistently across
all models.
Subsequently,severalhyperparameterswerelearnedthroughtheoptimizationprocess.Thenumberofneurons
in the first layer was explored within a range of 70% to 200% of the number of variables, while for subsequent
layers, the algorithm initiated the search with the number of neurons from the previous layer. The learning
|     |     |     |     |     | 10−2, | 10−3, | 10−4. |     |     |
| --- | --- | --- | --- | --- | ----- | ----- | ----- | --- | --- |
rate was selected from a list of three values: and The penalization magnitude and the
convexity trade-off (elastic net) were determined by sampling penalty values from a uniform distribution.
Hyperparameters\Model ElasticNet Lasso Ridge DropOut BatchNorm
| Num.Layers |     |     | 3   |     | 3   |     | 3   | 3   | 9   |
| ---------- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
Num.Neurons 37,25,21 25,21,25 37,33,33 25,41,37 33,33,37,37,37,37,49,45,97
| LearningRate |     |     | 0.01 |     | 0.01 |     | 0.01 | 0.001 | 0.01 |
| ------------ | --- | --- | ---- | --- | ---- | --- | ---- | ----- | ---- |
Penalty 0.9,0.8,0.1,0.3 0.1,0.5,0.06,0.5 0.6,0.8,0.2,0.01 - -
| Convexity   |     | 0.12,0.03,0.33,0.23 |     |     | -   |     | -   | -                       | -   |
| ----------- | --- | ------------------- | --- | --- | --- | --- | --- | ----------------------- | --- |
| DropoutRate |     |                     | -   |     | -   |     | -   | 0.1122,0.00025,0.000055 | -   |
Table 1
|     | –   | Optimal | Hyperparameters |     | for Different |     | Regularizations | in the Validation | Set. |
| --- | --- | ------- | --------------- | --- | ------------- | --- | --------------- | ----------------- | ---- |
To evaluate the predictive errors and information loss, cross-temporal validation techniques, specifically the
| Split Temporal | Cross-Validation |     | (STCV)      | approach, |         | were employed. |                |            |     |
| -------------- | ---------------- | --- | ----------- | --------- | ------- | -------------- | -------------- | ---------- | --- |
|                |                  |     | Elastic Net | Lasso     | Ridge   | Drop           | Out            | Batch Norm |     |
|                |                  |     | 1.02        | 1.03      | 1.01    |                | 1.99           | 1.02       |     |
|                |                  |     | Table       | 2 – Cross | Entropy | in             | the Validation | Set.       |     |
| 3.1.3 Model    | Assessment       |     |             |           |         |                |                |            |     |
Subsequently,thebestmodelsselectedfromthetrainingandvalidationsetsweretrained.Amongthedifferent
architectures considered, the Drop Out architecture consistently demonstrated superior performance in terms
of precision and information loss. Therefore, it was chosen as the best model for further analysis.
|     |     |     |            | Model | Loss          |     | Accuracy   |     |     |
| --- | --- | --- | ---------- | ----- | ------------- | --- | ---------- | --- | --- |
|     |     |     | ElasticNet |       | 1.0288±0.1241 |     | 58%±16.91% |     |     |
|     |     |     | Lasso      |       | 1.0405±0.1234 |     | 55%±16.88% |     |     |
|     |     |     | Ridge      |       | 1.0185±0.1273 |     | 57%±19%    |     |     |
|     |     |     | DropOut    |       | 0.9819±0.0996 |     | 55%±11.61% |     |     |
|     |     |     | BatchNorm  |       | 0.9386±0.1569 |     | 57%±17.64% |     |     |
Table 3
– The average of the metrics plus/minus one sample standard deviation, in the test set is presented using
STCV.
The predictions made by the model were compared to the pre-match odds provided by the bookmaker
Pinnacle Sports. This comparison was motivated by the belief that the odds reflect the collective wisdom of
the crowds [30]. In terms of accuracy, the model achieved a 54% accuracy rate, while the crowds achieved
51.5%. In comparison, the null models of "always bet on the home team," "always bet on a draw," and "always
bet on the away team" had accuracy rates of 38%, 20%, and 42% respectively. Regarding information loss,
the model achieved a value of 1.0318, while the crowds achieved 0.9966, and the historical frequencies up to
the 19th matchweek of the 2020/2021 season had an information loss value of 1.0631.
9

|     |     |     |         |     | MarketOdds |     |       | Prediction |            |
| --- | --- | --- | ------- | --- | ---------- | --- | ----- | ---------- | ---------- |
|     |     |     | DropOut |     |            |     | Home  | Draw       | Away Total |
|     |     |     |         |     | Home       |     | 60\55 | 0\0        | 16\21 76   |
|     |     |     |         |     | Draw       |     | 17\15 | 0\0        | 23\25 40   |
Observed
|     |     |     |     |     | Away  |     | 36\36   | 0\0 | 48\48 84  |
| --- | --- | --- | --- | --- | ----- | --- | ------- | --- | --------- |
|     |     |     |     |     | Total |     | 113\106 | 0\0 | 87\94 200 |
Table 4
– The confusion matrix compares the predictions of the models to the actual outcomes. The lower part of
the table corresponds to the predictions made by the models, while the last column represents the observed outcomes.
The elements on the left side of the diagonals correspond to the predictions made by the Drop Out model, while the
| elements | on the | right | side represent | the | odds | ratios provided | by  | Pinnacle | Sports. |
| -------- | ------ | ----- | -------------- | --- | ---- | --------------- | --- | -------- | ------- |
3.2 Portfolios
This section presents the results of the optimal portfolios based on quadratic and logarithmic utilities. It
is important to note the following assumptions and constraints throughout the analysis: no more than 100
percent of the wealth can be bet, short selling is not allowed, the risk-free asset has a zero return, money is
infinitely divisible, the portfolio is also infinitely divisible2. Without loss of generality the initial wealth is set
QJ38R
| to $1. Gains | are | reinvested |     | each matchweek, |     | i.e. W | =     | (ℓ). |     |
| ------------ | --- | ---------- | --- | --------------- | --- | ------ | ----- | ---- | --- |
|              |     |            |     |                 |     |        | n J19 | i    |     |
Four types of scenarios were considered for the portfolios. Each strategy was evaluated under two scenarios:
restricted betting, where only a single event per match can be bet upon, and unrestricted betting, allowing
for multiple bets per match. Furthermore, portfolios were examined for both full strategies and fractional
strategies at f =17%. The optimal fraction of 17% for this set was determined after conducting two hundred
Dirichletsimulationsinthevalidationset.Inpractice,itiscommontouse25%oftheKellyCriterionstrategy
for betting purposes. The decision to split the bets is based on the insight that under-betting is preferable to
| over-betting, | as  | indicated | by  | E. Thorp | [21]. |     |     |     |     |
| ------------- | --- | --------- | --- | -------- | ----- | --- | --- | --- | --- |
Figure 2 – Plot of the median final wealth curve obtained by two hundred Dirichlet(1) simulations on the
| validation | set.     |            |     |     |     |     |     |     |     |
| ---------- | -------- | ---------- | --- | --- | --- | --- | --- | --- | --- |
| 3.2.1      | Complete | Strategies |     |     |     |     |     |     |     |
In the test set, there are 20 matchweeks, with 10 matches taking place on each match day. Each match
has three possible outcomes: home win, draw, or away win. The results of one match are independent of
the results of the other matches. Consequently, there are M = Prm = 3×10 = 30 possible bets and
i
| Qrm |      |         |     |              |     |          |     |            | i   |
| --- | ---- | ------- | --- | ------------ | --- | -------- | --- | ---------- | --- |
| N = | =310 | =59,049 |     | combinations | of  | outcomes | per | matchweek. |     |
|     | i i  |         |     |              |     |          |     |            |     |
For portfolios with logarithmic utilities, the optimal bets were determined by optimizing the Multiple
Simultaneous Kelly Criterion (13) using the SQP algorithm. On average, this model took approximately 20.9
seconds to converge per fixture. However, it should be noted that the numerical algorithm did not converge
for matchweek 23 due to gradient overflow. Despite this challenge, it was decided to use the stakes from
the last iteration of the algorithm as an approximation for that matchweek. Although it is important to
acknowledge this approximation, it was necessary in order to maintain the continuity of the analysis and
ensure the inclusion of matchweek 23 in the overall assessment of the strategies.
| 2. For | numerical | purposes, |     | any wager | less than | 0.0001 | was considered |     | negligible. |
| ------ | --------- | --------- | --- | --------- | --------- | ------ | -------------- | --- | ----------- |
10

In the case of quadratic utilities, the optimal portfolios were obtained by maximizing the Sharpe Ratio
through the solution of the convex optimization problem (7) using the SQP algorithm. On average, the
algorithm took 5.3 seconds per fixture to converge. It is worth mentioning that all optimizations successfully
| converged | for the | Sharpe | Ratio | criterion. |     |     |     |     |     |
| --------- | ------- | ------ | ----- | ---------- | --- | --- | --- | --- | --- |
Figure3–PlotsofwealthW
n undercompletestrategiesforbothutilities.Thelinerepresentstheaccumulated
wealth up to the i-the matchweek and the bars represent the profit or loss for the given matchweek.
Three matches with arbitrage opportunities across three different matchweeks were identified. One notable
example is the match between Everton and Aston Villa on June 5, 2021, which had a commission of
tt=−0.0085. The following table provides a summary of the performance of both strategies in comparison to
| the match | featuring | arbitrage | on  | that   | particular | match  | day.       |        |        |
| --------- | --------- | --------- | --- | ------ | ---------- | ------ | ---------- | ------ | ------ |
|           |           |           |     |        |            |        |            | ℓ(S)   | ℓ(K)   |
|           |           | Result    |     | pˆ     | o          | o−1    | o−1/(1+tt) |        |        |
|           |           |           |     |        |            |        |            | ∗      | ∗      |
|           |           | Home      |     | 42.34% | 2.07       | 48.31% | 48.73%     | 48.71% | 0.52%  |
|           |           | Draw      |     | 32.08% | 3.7        | 27.03% | 27.26%     | 27.25% | 7.35%  |
|           |           | Away      |     | 25.58% | 4.2        | 23.81% | 24.01%     | 24.01% | 4.04%  |
|           |           | Total     |     | 100.0% | -          | 99.1%  | 100.0%     | 99.7%  | 11.91% |
Table 5 – Sharpe Criterion ℓ(S) and Kelly ℓ(K) strategies for the 2021 Everton v.s. Aston Villa match.
|                  |     |            |     | ∗   |     | ∗   |     |     |     |
| ---------------- | --- | ---------- | --- | --- | --- | --- | --- | --- | --- |
| 3.2.2 Restricted |     | Strategies |     |     |     |     |     |     |     |
The restricted betting samŚple space consists of the event with the highest expected value. Mathematically,
|     |     |     | r (cid:8) | (cid:12) |     |     |     |     | (cid:9) |
| --- | --- | --- | --------- | -------- | --- | --- | --- | --- | ------- |
it can be defined as Ω:= ω (cid:12)k =argmax {E[ϱ ]}, j =1,2,...,m . Consequently, the number of
|     |     |     | i   | k   |     | j i,j |     | i   |     |
| --- | --- | --- | --- | --- | --- | ----- | --- | --- | --- |
=210,
possible outcomes is reduced to N and the total number of bets is M =3×10. The algorithms for
both utilities exhibited convergence, with an average convergence time of approximately 1 second for all
| match days, | and | there were | no  | instances | of non-convergence. |     |     |     |     |
| ----------- | --- | ---------- | --- | --------- | ------------------- | --- | --- | --- | --- |
The table below presents the portfolios derived from the Kelly Criterion and the Sharpe Ratio Criterion for
the final matchweek of the English Premier League. It is noteworthy that the Kelly criterion never wagers the
11

Figure 4
– Plots depicting the wealth W n under restricted strategies for both quadratic and logarithmic
utilities.
entire wealth, unlike the Sharpe Ratio criterion. Additionally, while the two criteria allocate similar amounts
| for each event, | the magnitude | of the largest | bet differs | between them. |     |     |
| --------------- | ------------- | -------------- | ----------- | ------------- | --- | --- |
Home Arsenal AstonVilla Fulham Leeds Leicester Liverpool Man.City Sheffield Westham Wolves
Away Brighton Chelsea Newcastle WestBrom Tottenham Crystal Everton Burnley Southampton Man.United
| e   | D H    | A    | A A   | A H        | A A       | A    |
| --- | ------ | ---- | ----- | ---------- | --------- | ---- |
| o   | 4.46 7 | 3.41 | 7 3.5 | 18.32 1.47 | 2.45 5.03 | 2.75 |
pˆ 26.25% 31.66% 41.48% 26.85% 31.58% 10.17% 75.39% 48.46% 25.11% 41.88%
E[ϱ] 17.07% 121.65% 41.45% 87.95% 10.53% 86.24% 10.82% 18.73% 26.31% 15.17%
Strategies
Kelly 3.23% 17.89% 12.77% 12.05% 2.65% 3.93% 14.33% 8.56% 4.47% 5.61%
Sharpe 4.44% 11.50% 14.72% 9.16% 3.99% 2.82% 27.05% 12.52% 5.54% 8.26%
Table 6 – Restricted strategies for the final day of the 20/21 EPL. The events e denote bets on home win H, draw
| D or away win     | A.          |     |     |     |     |     |
| ----------------- | ----------- | --- | --- | --- | --- | --- |
| 3.2.3 Portfolios’ | Performance |     |     |     |     |     |
The metrics for the eight portfolios for the 20 fixtures are summarized below, including the metrics pval bets
and pval wealth. The pval bets metric represents the p-value of the hypothesis test that the average of the
betting outcomes is not positive. Similarly, the pval wealth metric is the p-value for the hypothesis that the
| wealth obtained | in the matchweeks | is not | positive. |     |     |     |
| --------------- | ----------------- | ------ | --------- | --- | --- | --- |
4 Conclusions
This study aimed to address several key aspects: first, identifying the optimal betting strategy for a rational
gambler seeking to maximize expected utility, taking into account logarithmic or quadratic utilities. Second,
analyzing the characteristics and performance of complete and restricted betting strategies to gain insights
into their respective qualities. Third, exploring the qualitative and quantitative differences between portfolios
12

|     | Strategy         |     | Sharpe Kelly | Kelly Sharpe | Kelly Sharpe | Kelly Sharpe |
| --- | ---------------- | --- | ------------ | ------------ | ------------ | ------------ |
|     | Model Restricted |     | Yes Yes      | No No        | Yes No       | No Yes       |
|     | Fracción         |     | 17% 17%      | 17% 17%      | 100% 100%    | 100% 100%    |
|     | FinalWealth      |     | 135% 111%    | 102% 97%     | 24% 16%      | 3% 0%        |
|     | NumberofBets     |     | 196 195      | 319 323      | 195 323      | 319 176      |
|     | AverageStake     |     | 17% 14%      | 17% 17%      | 83% 100%     | 98% 100%     |
|     | Hits             |     | 33% 33%      | 30% 30%      | 33% 30%      | 30% 32%      |
|     | SharpeAverage    |     | 0.62 0.58    | 0.64 1.41    | 0.58 1.41    | 0.64 0.62    |
Metrics
|     | Log-GrowthAverage |     | 0.06 0.06 | 0.07 0.04 | 0.21 0.16 | 0.23 -∞   |
| --- | ----------------- | --- | --------- | --------- | --------- | --------- |
|     | VolatilityAverage |     | 0.01 0.02 | 0.02 0.00 | 0.56 0.13 | 0.54 0.38 |
|     | Bettingpval       |     | 0.21 0.35 | 0.42 0.50 | 0.35 0.50 | 0.42 0.35 |
|     | Wealthpval        |     | 0.16 0.33 | 0.41 0.50 | 0.33 0.50 | 0.41 0.31 |
Table 7 – Summary statistics of the performance for each of the portfolios throughout the test period.
constructedbasedontheKellyCriterionandtheSharpeRatioCriterioninareal-lifebettingscenario.Fourth,
developing statistical learning models to forecast outcomes in the English Premier League. Notably, this
study made significant contributions by introducing a matrix-based formulation (11) for the multivariate
Kelly Criterion and formulating the optimization problem for the multiple and simultaneous Kelly Criterion
(13), enhancing the understanding and applicability of these approaches in practical settings.
The successful demonstration of the first objective of this study involved the development of a systematic
method to identify optimal bets within the framework of (D,E,C,(⪰)). The method followed a step-by-step
approach: first, by defining the set E to determine the elements of C, and subsequently constructing the
set D from these two sets. Second, the probabilities of the joint events were estimated. Third, the optimal
decision d was determined by maximizing the expected utility of returns, denoted as E[u(R(ℓ))], while
ℓ∗
ensuring that d belongs to the set D. Finally, appropriate metrics were defined to assess the performance of
ℓ∗
| the strategies | in terms | of returns. |     |     |     |     |
| -------------- | -------- | ----------- | --- | --- | --- | --- |
Regarding the second aspect investigated, it was observed that although the restricted strategies exhibited
betterconvergenceandhigherreturnscomparedtothecompletestrategies,theyalsodisplayedhighervariance
and lower diversification. Notably, in extreme cases, the Sharpe Ratio criterion led to the possibility of the
player’s ruin, as evidenced by the complete loss of funds two weeks prior to the conclusion of the study.
Moreover, it was theoretically established that the advantages of exploiting arbitrage opportunities diminish
whenstakesarelimited.Furthermore,thenarrowingofthesetofpossiblebetsinrestrictedstrategiesresulted
in a compromise of the fundamental properties of the criteria. Both the Kelly Criterion and the Sharpe Ratio
Criterion exhibit similarities and differences in their portfolio outcomes. Firstly, unlike portfolios based on the
Sharpe Ratio, Kelly-based portfolios offer protection against the risk of player ruin. For instance, on average,
the full investment strategy and the Kelly-constrained strategy wagered 98% and 83% of the total wealth,
respectively.Secondly,itisnoteworthythatthelogarithmicgrowthachievedthroughtheKellyCriterionisnot
invariant to fractional bets, which sets it apart from the Sharpe Ratio approach. Consequently, fractionalizing
the Kelly strategy prior to optimization results in a distinct strategy compared to the fractional strategy fℓ
derived post-optimization.
Thirdly, it is noteworthy that portfolios utilizing logarithmic utilities tend to exhibit relatively lower levels of
diversification compared to portfolios employing quadratic utilities, as a proportion of the total stake invested
in the portfolio. This observation was addressed by examining the maximum stake per matchweek relative to
the total amount wagered in the portfolio, revealing that the Kelly Criterion maximum bet averaged 29.7%
compared to the maximum Sharpe Ratio’s bet average of 25.9%. Consequently, logarithmic portfolios tend to
display higher volatility, resulting in more pronounced gains or losses. However, when considering the total
budget of $1, the maximum Kelly Criterion stakes average 1.9% less than the Sharpe Ratio approach. This
discrepancy arises due to the logarithmic nature of the growth function G(ℓ), which tends towards negative
P
| infinity as | ℓ approaches | 1, as demonstrated | by  | Thorp [21]. |     |     |
| ----------- | ------------ | ------------------ | --- | ----------- | --- | --- |
i i
Fourth, while the constituent elements of the portfolios are similar for both the Kelly Criterion and the
Sharpe Ratio Criterion (see Table 6), the strategies themselves are not proportionally aligned between the
two methods. This divergence is evident even in extreme cases such as arbitrage, where notable differences
| are observed | in the resulting | portfolios | (see Table | 5). |     |     |
| ------------ | ---------------- | ---------- | ---------- | --- | --- | --- |
In regards to the deep learning model, several considerations need to be addressed. Despite the advantages
in terms of predictive power, flexibility, and relaxed assumptions offered by neural networks in modeling
sporting events, it is important to acknowledge that the present study faced limitations due to the low
volume of available data. Nevertheless, employing a deep learning approach still represents an improvement
13

over traditional multinomial regression for sports modeling. Furthermore, the selection of variables used in
the model remains an area of ongoing investigation. It is evident that there is a deficiency in the number
of variables available to accurately determine match outcomes, particularly at the individual player level.
Despite this limitation, Zimmerman suggests that there exists an empirical benchmark of 75% in terms of
predictiveaccuracyforsportingevents[3].Moreover,Hubáčekemphasizesthattheselectionofvariablesholds
greater significance than the specific statistical model employed used [34]. These perspectives underscore
the importance of further refining the variable selection process to enhance the predictive capabilities of the
model.
Figure 5 – Inter-temporal and final distribution of 500 simulated strategies. The final wealth of these
strategies is compared with that of the best model.
Finally,itisimperativetovalidatetheunderlyingassumptionsofthemodels.Thecornerstoneofthedeveloped
method relies on the premise that the actual probabilities of events are known. However, upon examining the
predictions’variabilityinTable3andtheclassificationerrorsillustratedinTable4,doubtsariseregardingthe
veracity of this assumption. Notably, the model’s a priori cross entropy was anticipated to be 1.0318, whereas
the empirical entropy based on frequencies amounts to 1.0631. Furthermore, the maximum entropy for a
three-event phenomenon is calculated to be 1.0986. Consequently, the certainty surrounding this assumption
is called into question.
Furthermore,itiscrucialtoevaluatewhetherthemodel’sperformanceof35.8%canbeattributedto"luck"or
"skill."Toaddressthis,themodelissubjectedtoatestagainst500Dirichletsimulationswithunitparameters,
conducted within the same test period but without restrictions and employing strategies bounded to the
same fraction f as the model in question. The results reveal that, on average, the model outperforms 78
out of 100 simulations. This serves as compelling evidence that the model’s performance extends beyond
mere chance. Nevertheless, despite investigating the relationship between log-growth and performance for the
simulations, no linear evidence supporting such a connection is found (p-value of 0.595).
4.1 Future Research
Thefindingsandhypothesesexploredinthisstudyopenupvariousavenuesforfutureresearch.Theseavenues
span both financial methodologies and predictive modeling in the context of sports betting.
From a financial perspective, it would be of great theoretical and empirical interest to examine the long-
term behavior of returns when encountering arbitrage opportunities. Exploring regularization techniques,
particularly in the context of L regularization for betting portfolios, could also yield valuable insights.
2
Additionally, investigating the divergences in portfolio composition and returns between restricted and full
strategies, considering both quadratic and logarithmic utilities, through simulation studies would provide
further understanding.
In the realm of predictive modeling, there are multiple aspects worth exploring. One avenue is adopting a
Bayesian perspective to analyze the prediction problem, complementing the frequentist approach employed in
this research. Furthermore, incorporating player-level data in addition to aggregate team data could enhance
the predictive model’s accuracy and granularity. The inclusion of data from other soccer leagues could also
contribute to a more comprehensive and robust modeling approach.
It is important to acknowledge that the work presented in this study is grounded in the Von Neumann and
Morgenstein’s Axioms of Preference. However, it is well-known that these axioms may not always hold in
14

reality. Exploring the disparities between theoretical preferences and empirical observations, given the same
available information, would shed light on the limitations and challenges associated with relying solely on
axiomatic models. Furthermore, investigating optimal policies under Reinforcement Learning models could
provide valuable insights into the dynamic decision-making processes within the realm of sports betting.
Overall, the future research directions outlined above have the potential to further advance the understanding
of financial strategies, predictive modeling approaches, and the complex dynamics of decision-making in
| sports betting | beyond |     | this paper. |     |     |     |     |     |     |     |     |     |     |
| -------------- | ------ | --- | ----------- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
Appendix
The apendix provide a list and description of the three databases utilized in this study for the estimation
of probabilities and obtaining odds from various bookmakers. The variables employed in the prediction of
match outcomes, with a dagger (†) indicating their usage, and the target variable marked by an asterisk (∗),
are also specified.
| Football      | Data       | U.K.  |               |          |        |         | Generated     | Variables   |     |     |       |                |     |
| ------------- | ---------- | ----- | ------------- | -------- | ------ | ------- | ------------- | ----------- | --- | --- | ----- | -------------- | --- |
| The "Football | Data       | U.K." | database      | contains |        | records |               |             |     |     |       |                |     |
|               |            |       |               |          |        |         | — †matchweek: | The         | day | on  | which | the respective |     |
| representing  | individual |       | matches       | played   | in the | English |               |             |     |     |       |                |     |
|               |            |       |               |          |        |         | matches       | are played. |     |     |       |                |     |
| Premier       | League     | from  | the 2013/2014 |          | season | through |               |             |     |     |       |                |     |
the 2020/2021 season. The database includes a range — ∗result: The variable ftr renamed.
| of variables | that | provide | valuable | insights | into | match |     |     |     |     |     |     |     |
| ------------ | ---- | ------- | -------- | -------- | ---- | ----- | --- | --- | --- | --- | --- | --- | --- |
characteristics and team performance. However, it — season: Season in which they are playing. If the
should be noted that a subset of variables was exclu- season is 2013/2014, 13 is captured.
| ded from        | the analysis |         | for matches | prior  | to       | 2019, | as       |                     |       |         |            |        |          |
| --------------- | ------------ | ------- | ----------- | ------ | -------- | ----- | -------- | ------------------- | ----- | ------- | ---------- | ------ | -------- |
|                 |              |         |             |        |          |       | — maxo_: | The maximum         |       | odds    | for the    | three  | possible |
| these variables | were         | not     | available   | in the | reported | files |          |                     |       |         |            |        |          |
|                 |              |         |             |        |          |       | outcomes | (H, T,              | V) of | the six | bookmakers |        | mentio-  |
| during that     | time         | period. |             |        |          |       |          |                     |       |         |            |        |          |
|                 |              |         |             |        |          |       | ned      | at the beginning.   |       | Note:   | Pinnacle   | Sports | final    |
|                 |              |         |             |        |          |       | odds     | are not considered. |       | Note    | 2:         | These  | are the  |
| Fetched         | Variables    |         |             |        |          |       |          |                     |       |         |            |        |          |
|                 |              |         |             |        |          |       | odds     | used for betting.   |       |         |            |        |          |
— date:Dateinday/month/yearonwhichthematch
|     |     |     |     |     |     |     | — market_tracktake: |     | The | market | commission. |     | That |
| --- | --- | --- | --- | --- | --- | --- | ------------------- | --- | --- | ------ | ----------- | --- | ---- |
took place.
|             |      |      |          |         |     |          | is, the | sum of   | the inverse | of  | the | maximum | odds |
| ----------- | ---- | ---- | -------- | ------- | --- | -------- | ------- | -------- | ----------- | --- | --- | ------- | ---- |
| — hometeam: | Home | team | name.    |         |     |          |         |          |             |     |     |         |      |
|             |      |      |          |         |     |          | found   | for each | outcome.    |     |     |         |      |
| — awayteam: | Name | of   | the team | playing | as  | visitor. |         |          |             |     |     |         |      |
— fthg: Goals scored at the end of the home team’s — diff_: The relative difference between the odds -
|     |     |     |     |     |     |     | without | the respective |     | commission |     | of the | collected |
| --- | --- | --- | --- | --- | --- | --- | ------- | -------------- | --- | ---------- | --- | ------ | --------- |
game.
— ftag: Goals scored at the end of the game by the and the final Pinnacle Sports odds.
| away         | team.        |      |          |                    |      |       |            |     |     |     |     |     |     |
| ------------ | ------------ | ---- | -------- | ------------------ | ---- | ----- | ---------- | --- | --- | --- | --- | --- | --- |
| — ftr: Final | score.       | The  | possible | values             | are: | H, D, | A.         |     |     |     |     |     |     |
| Which        | represent    | that | the      | home team          | won, | drew  | Understats |     |     |     |     |     |     |
| or that      | the visiting |      | team     | won, respectively. |      |       |            |     |     |     |     |     |     |
— referee:Nameofthemainrefereewhodirectedthe
|     |     |     |     |     |     |     | The Understats | database |     | provides | match-level |     | data |
| --- | --- | --- | --- | --- | --- | --- | -------------- | -------- | --- | -------- | ----------- | --- | ---- |
match.
|     |     |     |     |     |     |     | for each | team in the | English | Premier |     | League. | Each |
| --- | --- | --- | --- | --- | --- | --- | -------- | ----------- | ------- | ------- | --- | ------- | ---- |
— _h,_d,_a:Thebookmakers’oddsforthepossible
|          |             |        |          |             |            |            | record        | in the table | represents |       | a match | that    | a team |
| -------- | ----------- | ------ | -------- | ----------- | ---------- | ---------- | ------------- | ------------ | ---------- | ----- | ------- | ------- | ------ |
| outcomes | of the      | match. | The      | information |            | is collec- |               |              |            |       |         |         |        |
|          |             |        |          |             |            |            | has played,   | rather       | than the   | match | itself. | This    | means  |
| ted      | on Tuesdays | and    | Fridays. | The         | bookmakers |            |               |              |            |       |         |         |        |
|          |             |        |          |             |            |            | that if there | are 380      | matches    | in    | the     | Premier | League |
are : in a season, there will be 760 records in this table for
| —   | b365: Bet365.    |     |     |     |     |     |                 |         |      |              |     |     |          |
| --- | ---------------- | --- | --- | --- | --- | --- | --------------- | ------- | ---- | ------------ | --- | --- | -------- |
|     |                  |     |     |     |     |     | that season.    |         |      |              |     |     |          |
| —   | bw: Bwin.        |     |     |     |     |     |                 |         |      |              |     |     |          |
|     |                  |     |     |     |     |     | It is important | to note | that | observations |     | for | teams on |
| —   | iw: Interwetten. |     |     |     |     |     |                 |         |      |              |     |     |          |
thefirstmatchweekofeachseasonwereremovedfrom
| —   | ps: Pinnacle | Sports. |     |     |     |     |              |         |         |     |          |         |     |
| --- | ------------ | ------- | --- | --- | --- | --- | ------------ | ------- | ------- | --- | -------- | ------- | --- |
|     |              |         |     |     |     |     | the dataset. | This is | because | the | variance | between | the |
— vc: Victor Chandler. last game of the previous season and the first game
| —   | wh: William | Hill. |     |     |     |     |                |        |       |     |         |       |        |
| --- | ----------- | ----- | --- | --- | --- | --- | -------------- | ------ | ----- | --- | ------- | ----- | ------ |
|     |             |       |     |     |     |     | of the current | season | tends | to  | be very | large | due to |
— †psch,pscd,psca:PinnacleSports’finalodds,that changes in the player market and initial team perfor-
is,aninstantbeforethematchstarts,fortheresult mances, as mentioned on the present work. Removing
that the home team wins, draws or that the away these observations helps to avoid potential biases in
| team | wins. |     |     |     |     |     | the data | caused by | these | factors. |     |     |     |
| ---- | ----- | --- | --- | --- | --- | --- | -------- | --------- | ----- | -------- | --- | --- | --- |
15

Fetched Variables — team_name: Name with which Understats identi-
|                  |      |         |            |         |        |          |     | fies the     | team.   |     |       |            |         |
| ---------------- | ---- | ------- | ---------- | ------- | ------ | -------- | --- | ------------ | ------- | --- | ----- | ---------- | ------- |
| — h_a: Character |      | that    | represents | whether |        | the team |     |              |         |     |       |            |         |
|                  |      |         |            |         |        |          | —   | league_name: | Name    | by  | which | Understats | identi- |
| plays as         | home | or away | team,      | whose   | values | are      | a,  |              |         |     |       |            |         |
|                  |      |         |            |         |        |          |     | fies the     | league. |     |       |            |         |
h, respectively.
|     |     |     |     |     |     |     | —   | year: Season | number | of the | match. | If  | the season is |
| --- | --- | --- | --- | --- | --- | --- | --- | ------------ | ------ | ------ | ------ | --- | ------------- |
— xG:Numberofgoalsexpectedinthematchbythe
|     |     |     |     |     |     |     |     | 2013/2014, | 2013 is | captured. |     |     |     |
| --- | --- | --- | --- | --- | --- | --- | --- | ---------- | ------- | --------- | --- | --- | --- |
team.
|               |       |          |          |     |        |       | —   | matchweek:Dayoftheseasonofthecurrentmatch. |               |     |           |     |     |
| ------------- | ----- | -------- | -------- | --- | ------ | ----- | --- | ------------------------------------------ | ------------- | --- | --------- | --- | --- |
| — xGA: Number |       | of goals | expected |     | in the | match | by  |                                            |               |     |           |     |     |
|               |       |          |          |     |        |       |     | There are                                  | 38 matchweeks |     | in total. |     |     |
| the opposing  | team. |          |          |     |        |       |     |                                            |               |     |           |     |     |
— npxG: Number of expected goals in the match by Generated Variables
| the team | without | taking | penalties |     | into | account. |     |     |     |     |     |     |     |
| -------- | ------- | ------ | --------- | --- | ---- | -------- | --- | --- | --- | --- | --- | --- | --- |
— npxGA:Numberofgoalsexpectedinthematchby — †position_table :The position in tables for the
the opposing team without taking penalties into current day before the games.
| account. |     |     |     |     |     |     | —   | †total_points:Thetotalpointsoftheteamforthe |     |     |     |     |     |
| -------- | --- | --- | --- | --- | --- | --- | --- | ------------------------------------------- | --- | --- | --- | --- | --- |
— npxGD: Difference between npxG and npxGA. current day before the games.
| deep3:      |         |           |     |           |     |          | —   | †promoted_team:Dummyvariableindicatingwhe- |          |          |     |        |            |
| ----------- | ------- | --------- | --- | --------- | --- | -------- | --- | ------------------------------------------ | -------- | -------- | --- | ------ | ---------- |
| —           | Number  | of passes |     | completed | by  | the team |     |                                            |          |          |     |        |            |
|             |         |           |     |           |     |          |     | ther the                                   | team was | promoted |     | to the | EPL in the |
| in the last | quarter | of        | the | court -on | the | opposing |     |                                            |          |          |     |        |            |
| team’s      | side.   |           |     |           |     |          |     | current                                    | season.  |          |     |        |            |
— deep_allowed1: Number of passes completed by — †big_six: Dummy variable that indicates whether
|              |        |        |     |              |     |           |     | the team        | is a Big   | Six. That | is,        | if the | team is Ar- |
| ------------ | ------ | ------ | --- | ------------ | --- | --------- | --- | --------------- | ---------- | --------- | ---------- | ------ | ----------- |
| the opposing | team   | in     | the | last quarter | of  | the court |     |                 |            |           |            |        |             |
|              |        |        |     |              |     |           |     | senal, Chelsea, | Liverpool, |           | Manchester |        | City, Man-  |
| -on the      | team’s | side-. |     |              |     |           |     |                 |            |           |            |        |             |
— scored: Number of goals scored by the team in the chester United or Tottenham.
| match. |     |     |     |     |     |     | —   | season:    | The last two | digits | of the   | variable | year. |
| ------ | --- | --- | --- | --- | --- | --- | --- | ---------- | ------------ | ------ | -------- | -------- | ----- |
|        |     |     |     |     |     |     | —   | †npxGD_ma: | It           | is the | weighted | average, | with  |
— missed:Numberofgoalsconcededbytheopposing
team in the match. ξ = 0.1, of the npxGD from the first record of
|     |     |     |     |     |     |     |     | the team | until the | current | matchday |     | prior to the |
| --- | --- | --- | --- | --- | --- | --- | --- | -------- | --------- | ------- | -------- | --- | ------------ |
— xpts:Numberofexpectedpoints.Itistheexpected
games.
| result for       | the | team.  |       |         |       |          |     |             |        |          |     |           |          |
| ---------------- | --- | ------ | ----- | ------- | ----- | -------- | --- | ----------- | ------ | -------- | --- | --------- | -------- |
|                  |     |        |       |         |       |          | —   | †npxGD_var: | Is the | weighted |     | variance, | with ξ = |
| — result: Result |     | of the | match | for the | team. | Possible |     |             |        |          |     |           |          |
values are w, d, l representing that the team won, 0.1, of the npxGD from the team’s first record to
|              |          |                |               |      |     |       |     | the present | day prior | to  | the games. |     |     |
| ------------ | -------- | -------------- | ------------- | ---- | --- | ----- | --- | ----------- | --------- | --- | ---------- | --- | --- |
| drew or      | lost the | match,         | respectively. |      |     |       |     |             |           |     |            |     |     |
| — date: Date | in       | year-month-day |               | when | the | match |     |             |           |     |            |     |     |
SoFIFA
took place.
— wins, draws, loses: Dummy variables representing The author utilized web scraping techniques to down-
| whether | the team | won, | drew | or  | lost the | match, |      |        |          |        |      |     |             |
| ------- | -------- | ---- | ---- | --- | -------- | ------ | ---- | ------ | -------- | ------ | ---- | --- | ----------- |
|         |          |      |      |     |          |        | load | tables | from the | SoFIFA | page | for | the English |
respectively.
|     |     |     |     |     |     |     | Premier | League. | The | data | obtained | represents | the |
| --- | --- | --- | --- | --- | --- | --- | ------- | ------- | --- | ---- | -------- | ---------- | --- |
— pts: Points obtained by the result of the match for statistics of teams for each week of each season, with
the team. Winning, drawing or losing awards 3, 1 a one-matchday delay to reflect the team’s status in
and 0 points, respectively. the corresponding week prior to the matches to be
— ppda.att1:Totalpassesmadebytheteamwhenat-
played.
tackingdividedbythenumberofdefensiveactions
|                 |     |           |                |       |          |         | In the | dataset, | each record    | represents    |       | a team | in a spe-    |
| --------------- | --- | --------- | -------------- | ----- | -------- | ------- | ------ | -------- | -------------- | ------------- | ----- | ------ | ------------ |
| of the opposing |     | team      | (interceptions |       | +        | tackles | +      |          |                |               |       |        |              |
|                 |     |           |                |       |          |         | cific  | week.    | However, there | are           | cases | where  | more than    |
| fouls). Metric  |     | suggested | by             | Colin | Trainor. |         |        |          |                |               |       |        |              |
|                 |     |           |                |       |          |         | one    | team’s   | statistics     | were reported |       | in a   | single week. |
— ppda.def1:Totalpassesmadebytheteamwhende-
|     |     |     |     |     |     |     | To  | address | this, only | the last | record | reported | on the |
| --- | --- | --- | --- | --- | --- | --- | --- | ------- | ---------- | -------- | ------ | -------- | ------ |
fendingdividedbythenumberofdefensiveactions
pageforeachweekwasconsidered.Ininstanceswhere
| by the | opposing | team. |     |     |     |     |     |     |     |     |     |     |     |
| ------ | -------- | ----- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
thereisnorecordavailableforaparticularweek,data
| — ppda.att1: | Total | passes |     | made by | the | opposing |      |              |      |     |          |          |     |
| ------------ | ----- | ------ | --- | ------- | --- | -------- | ---- | ------------ | ---- | --- | -------- | -------- | --- |
|              |       |        |     |         |     |          | from | the previous | week | was | utilized | instead. |     |
teamwhenattackingdividedbythenumberofthe
| team’s    | defensive | actions   | (interceptions |          |          | + tackles | Fetched | Variables |     |     |     |     |     |
| --------- | --------- | --------- | -------------- | -------- | -------- | --------- | ------- | --------- | --- | --- | --- | --- | --- |
| + fouls). | Metric    | suggested |                | by Colin | Trainor. |           |         |           |     |     |     |     |     |
— ppda_allowed.def1: Total passes completed by the — name_team: Name under which SoFIFA identifies
| opposing | team | while | defending |     | divided | by the |     | the team. |     |     |     |     |     |
| -------- | ---- | ----- | --------- | --- | ------- | ------ | --- | --------- | --- | --- | --- | --- | --- |
number of defensive team actions. — id: Id with which SoFIFA identifies the team.
— team_id: Id with which Understats identifies the — †ova: Rating from 1 to 100 of the team’s overall
| team. |     |     |     |     |     |     |     | performance | up to | that week. |     |     |     |
| ----- | --- | --- | --- | --- | --- | --- | --- | ----------- | ----- | ---------- | --- | --- | --- |
3. These statistics present great inconsistencies with respect to the official Understats page. Likewise, since they
were obtained through an R and Python package, the methodology with which these variables were obtained is
unknown.
16

— †att: Rating from 1 to 100 of the team’s attack up — dp: Number of the team’s domestic prestige. It is
| to that             | week.       |          |             |              |                | rated      | from    | 1 to 20.      |               |          |             |
| ------------------- | ----------- | -------- | ----------- | ------------ | -------------- | ---------- | ------- | ------------- | ------------- | -------- | ----------- |
| — †mid:             | Rating from | 1        | to 100      | of the       | team’s average |            |         |               |               |          |             |
|                     |             |          |             |              |                | — †ip:     | Number  | of the        | international | prestige | of the      |
| up to               | that week.  |          |             |              |                | team.      | It is   | graded from   | 1 to          | 20.      |             |
| — †def:             | Rating from | 1        | to 100      | of the       | team’s defense |            |         |               |               |          |             |
|                     |             |          |             |              |                | — players: | Number  | of players    | registered    |          | by the team |
| up to               | that week.  |          |             |              |                |            |         |               |               |          |             |
|                     |             |          |             |              |                | to play    | in      | the current   | EPL season.   |          |             |
| — †transfer_budget: |             | Budget   | for         | the transfer | market,        |            |         |               |               |          |             |
|                     |             |          |             |              |                | — †saa:    | Average | age of        | the starting  | roster   | for that    |
| in millions         | of euros,   |          | of the team | for          | that season.   |            |         |               |               |          |             |
|                     |             |          |             |              |                | season     | as      | of that date. |               |          |             |
| — speed4:           | Type        | of speed | the team    | plays        | with.          |            |         |               |               |          |             |
— dribbling: Type of the number of dribbles with — taa: Average age of the team for that season at
plays2..
| which | the team |     |     |     |     | that | date. |     |     |     |     |
| ----- | -------- | --- | --- | --- | --- | ---- | ----- | --- | --- | --- | --- |
— passing:Typeofpasseswithwhichtheteamplays.
|                |             |        |        |       |                 | — date: | Date   | in year-month-day |        | when SoFIFA | publi-      |
| -------------- | ----------- | ------ | ------ | ----- | --------------- | ------- | ------ | ----------------- | ------ | ----------- | ----------- |
| They           | can be very | risky, | normal | or    | safe passes.2.  |         |        |                   |        |             |             |
|                |             |        |        |       |                 | shed    | the EA | Sports data       | of     | the teams.  |             |
| — positioning: | Formation   |        | with   | which | the team plays. |         |        |                   |        |             |             |
|                |             |        |        |       |                 | — fifa: | Name   | and number        | of the | EA          | Sports FIFA |
— crossing2:Typeofbandchangesinthepasseswith
|       |          |        |     |     |     | video | game. |     |     |     |     |
| ----- | -------- | ------ | --- | --- | --- | ----- | ----- | --- | --- | --- | --- |
| which | the team | plays. |     |     |     |       |       |     |     |     |     |
— aggression2: Aggressiveness with which the team — year_week: Date in year-week when SoFIFA pu-
blishedtheEASportsdataoftheteams.Thedate
defends.
|               |             |       |        |           |               | is in     | ISO 8601  | format. |     |     |     |
| ------------- | ----------- | ----- | ------ | --------- | ------------- | --------- | --------- | ------- | --- | --- | --- |
| — pressure2:  | Pressure    | with  | which  | the       | team defends. |           |           |         |     |     |     |
| — team_width: |             | Width | of the | formation | with which    |           |           |         |     |     |     |
| the           | team plays. |       |        |           |               |           |           |         |     |     |     |
|               |             |       |        |           |               | Generated | Variables |         |     |     |     |
— defender_line2:Typeofmarkwithwhichtheteam
| defends. |     |     |     |     |     | No new | variables | were transformed |     | or generated. |     |
| -------- | --- | --- | --- | --- | --- | ------ | --------- | ---------------- | --- | ------------- | --- |
Main Database
Themaindatabaseusedinthemachinelearningmodelsconsistsofvariousvariables,eachundergoingaspecific
transformation before being used to train the neural networks. It should be noted that the standardization or
normalization transformations applied to the variables have a time window of one matchweek, meaning that
the calculations are based on data from the same week. These transformations are important for ensuring
that the variables are appropriately scaled and prepared for input into the neural networks.
| 1. matchweek5           |     |     |     | 11. | npxGD_var_away     |     |     | 21. ova_away16             |     |     |     |
| ----------------------- | --- | --- | --- | --- | ------------------ | --- | --- | -------------------------- | --- | --- | --- |
| 2. position_table_home6 |     |     |     | 12. | big_six_away       |     |     | 22. att_away16             |     |     |     |
| 3. total_pts_7          |     |     |     | 13. | promoted_team_away |     |     | 23. mid_away16             |     |     |     |
| 4. npxGD_ma_home        |     |     |     | 14. | ova_home16         |     |     | 24. def_away16             |     |     |     |
| 5. npxGD_var_home       |     |     |     | 15. | att_home16         |     |     | 25. transfer_budget_away17 |     |     |     |
| 6. big_six_home         |     |     |     | 16. | mid_home16         |     |     | 26. ip_away16              |     |     |     |
| 7. promoted_team_home   |     |     |     | 17. | def_home16         |     |     | 27. saa_away14             |     |     |     |
8. position_table_away15 18. transfer_budget_home8 28. proba_h
| 9. total_pts_away16 |     |     |     | 19. | ip_home16  |     |     | 29. proba_d |     |     |     |
| ------------------- | --- | --- | --- | --- | ---------- | --- | --- | ----------- | --- | --- | --- |
| 10. npxGD_ma_away   |     |     |     | 20. | saa_home14 |     |     | 30. proba_a |     |     |     |
References
[1] Bruno De Finetti. Theory of probability: A critical introductory treatment, volume 6. John Wiley & Sons,
2017.
[2] Manuel Mendoza and Pedro Regueiro. Estadística bayesiana. Instituto Teconológico Autónomo de
| México, | 2011. |     |     |     |     |     |     |     |     |     |     |
| ------- | ----- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
4. Despite being variables with excellent information, for the 2019 seasons onwards, SoFIFA stopped updating
these values and they became constant for all teams. So these variables were no longer, in their entirety, informative.
| 5. Normalized.  | That        | is                | for say  | s=(x−x      | )/(x     | −x ).         |        |     |     |     |     |
| --------------- | ----------- | ----------------- | -------- | ----------- | -------- | ------------- | ------ | --- | --- | --- | --- |
|                 |             |                   |          |             | (1) (n)  | (1)           |        |     |     |     |     |
| 6. Inversely    | normalized. |                   | In other | words       | s=(x (n) | −x)/(x (n) −x | (1) ). |     |     |     |     |
| 7. Standarized. |             | i.e. t=(x−x¯)/sˆ. |          |             |          |               |        |     |     |     |     |
| 8. Normalized,  | with        | the               | maximum  | observation | cliffed  | at 100.       |        |     |     |     |     |
17

[3] Albrecht Zimmermann, Sruthi Moorthy, and Zifan Shi. Predicting college basketball match outcomes
using machine learning techniques: some results and lessons learned. arXiv preprint arXiv :1310.3607,
2013.
[4] Chris Whitrow. Algorithms for optimal allocation of bets on many simultaneous events. Journal of the
Royal Statistical Society: Series C (Applied Statistics), 56(5) :607–623, 2007.
[5] David Sumpter. Soccermatics: mathematical adventures in the beautiful game. Bloomsbury Publishing,
2016.
[6] Robin Jakobsson, Niklas Karlsson, et al. Testing market efficiency in a fixed odds betting market.
Technical report, 2007.
[7] ClaudeElwoodShannon.Amathematicaltheoryofcommunication.ACMSIGMOBILEmobilecomputing
and communications review, 5(1) :3–55, 2001.
[8] Solomon Kullback. Information theory and statistics. Courier Corporation, 1997.
[9] Michael A Nielsen. Neural networks and deep learning, volume 25. Determination press San Francisco,
CA, 2015.
[10] John Von Neumann and Oskar Morgenstern. Theory of games and economic behavior (commemorative
edition). Princeton university press, 2007.
[11] Daniel Kahneman. A perspective on judgment and choice: mapping bounded rationality. American
psychologist, 58(9) :697, 2003.
[12] Daniel Bernoulli. Exposition of a new theory on the measurement. Econometrica, 22(1) :23–36, 1954.
[13] Daniel Kahneman. Thinking, fast and slow. Macmillan, 2011.
[14] Harry M Markowitz. Portfolio selection. Yale university press, 1968.
[15] Mona A Elbannan. The capital asset pricing model: an overview of the theory. International Journal of
Economics and Finance, 7(1) :216–228, 2015.
[16] William F Sharpe. The sharpe ratio. Streetwise–the Best of the Journal of Portfolio Management,
3 :169–185, 1998.
[17] GerardCornuejolsandRehaTütüncü. Optimization methods in finance,volume5. CambridgeUniversity
Press, 2006.
[18] Edward O Thorp. Beat the Dealer: a winning strategy for the game of twenty one, volume 310. Vintage,
1966.
[19] Borel-cantelli strong law of large numbers, 2017.
[20] John L Kelly Jr. A new interpretation of information rate. In The Kelly capital growth investment
criterion: theory and practice, pages 25–34. World Scientific, 2011.
[21] Edward O Thorp. Optimal gambling systems for favorable games. Revue de l’Institut International de
Statistique, pages 273–293, 1969.
[22] Leo Breiman et al. Optimal gambling systems for favorable games. International Statistical Institute,
1961.
[23] Peter Smoczynski and Dave Tomkins. An explicit solution to the problem of optimizing the allocations
of a bettor’s wealth when wagering on horse races. Mathematical Scientist, 35(1) :10–17, 2010.
[24] Enzo Busseti, Ernest K Ryu, and Stephen Boyd. Risk-constrained kelly gambling. The Journal of
Investing, 25(3) :118–134, 2016.
[25] Sofascore. https ://sofifa.com/, 2023-05-25.
[26] Understat. https ://understat.com/, 2023-05-25.
[27] Football-data.co.uk. https ://www.football-data.co.uk/englandm.php, 2023-05-25.
[28] Mark J Dixon and Stuart G Coles. Modelling association football scores and inefficiencies in the football
betting market. Journal of the Royal Statistical Society: Series C (Applied Statistics), 46(2) :265–280,
1997.
[29] Pinnacle. https ://www.pinnacle.com/es/, 2023-05-25.
[30] James Surowiecki. The wisdom of crowds. Anchor, 2005.
[31] Robert Tibshirani. Regression shrinkage and selection via the lasso. Journal of the Royal Statistical
Society: Series B (Methodological), 58(1) :267–288, 1996.
[32] Aurélien Géron. Hands-on machine learning with Scikit-Learn, Keras, and TensorFlow: Concepts, tools,
and techniques to build intelligent systems. O’Reilly Media, 2019.
[33] Jorge Nocedal and Stephen J Wright. Numerical optimization. Springer, 1999.
[34] Ondřej Hubáček, Gustav Šourek, and Filip Železny`. Exploiting sports-betting market using machine
learning. International Journal of Forecasting, 35(2) :783–796, 2019.
18
