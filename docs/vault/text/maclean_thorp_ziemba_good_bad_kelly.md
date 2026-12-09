Good and bad properties of the Kelly criterion∗
Leonard C. MacLean,
Herbert Lamb Chair (Emeritus),School of Business,
Dalhousie University, Halifax, NS
Edward O. Thorp,
E.O. Thorp and Associates, Newport Beach, CA
Professor Emeritus, University of California, Irvine
William T. Ziemba,
Professor Emeritus, University of British Columbia, Vancouver, BC
Visiting Professor, Mathematical Institute, Oxford University, UK
ICMA Centre, University of Reading, UK
University of Bergamo, Italy
January 1, 2010
Abstract
WesummarizewhatweregardasthegoodandbadpropertiesoftheKellycriterion
and its variants. Additional properties are discussed as observations.
The main advantage of the Kelly criterion, which maximizes the expected value of the
logarithm of wealth period by period, is that it maximizes the limiting exponential growth
rate of wealth. The main disadvantage of the Kelly criterion is that its suggested wagers
may be very large. Hence, the Kelly criterion can be very risky in the short term.
In the one asset two valued payoff case, the optimal Kelly wager is the edge (expected
return) divided by the odds. Chopra and Ziemba (1993), reprinted in Section 2 of this
volume, following earlier studies by Kallberg and Ziemba (1981, 1984) showed for any
asset allocation problem that the mean is much more important than the variances and
co-variances. Errors in means versus errors in variances were about 20:2:1 in importance
as measured by the cash equivalent value of final wealth. Table 1 and Figure 1 show this
and illustrate that the relative importance depends on the degree of risk aversion. The
∗Special thanks go to Tom Cover and John Mulvey for helpful comments on an earlier draft of this
paper.
1

|     |     |     |     |     |     | Good and | bad properties |     |     |     |     |     | MacLean, | Thorp, | Ziemba |     |
| --- | --- | --- | --- | --- | --- | -------- | -------------- | --- | --- | --- | --- | --- | -------- | ------ | ------ | --- |
lower is the Arrow-Pratt risk aversion, R = −u(cid:48)(cid:48)(w)/u(cid:48)(w), the higher are the relative
A
errors from incorrect means. Chopra (1993) further shows that portfolio turnover is larger
for errors in means than for variances and for co-variances but the degree of difference in
the size of the errors is much less than the performance as shown in Figure 2.
Table 1: Average Ratio of Certainty Equivalent Loss for Errors in Means, Variances and
|        |     |     |     |     |     | Covariances. | Source:         | Chopra      | and            | Ziemba   | (1993) |           |                               |           |                       |     |
| ------ | --- | --- | --- | --- | --- | ------------ | --------------- | ----------- | -------------- | -------- | ------ | --------- | ----------------------------- | --------- | --------------------- | --- |
|        |     |     |     |     |     |              |                 |             | Errors         | in Means | Errors | in Means  | Errors in                     | Variances |                       |     |
|        |     |     |     |     |     |              | Risk Tolerance* |             | vs Covariances |          | vs     | Variances | vs Covariances                |           |                       |     |
|        |     |     |     |     |     |              | 25              |             | 5.38           |          | 3.22   |           | 1.67                          |           |                       |     |
|        |     |     |     |     |     |              | 50              |             | 22.50          |          | 10.98  |           | 2.05                          |           |                       |     |
|        |     |     |     |     |     |              | 75              |             | 56.84          |          | 21.42  |           | 2.68                          |           |                       |     |
|        |     |     |     |     |     |              |                 |             | ↓              |          | ↓      |           | ↓                             |           |                       |     |
|        |     |     |     |     |     |              |                 |             | 20             |          | 10     |           | 2                             |           |                       |     |
|        |     |     |     |     |     |              |                 |             | Error          | Mean     | Error  | Var       | Error Covar                   |           |                       |     |
|        |     |     |     |     |     |              |                 |             | 20             |          | 2      |           | 1                             |           |                       |     |
|        |     |     |     |     |     |              | ∗Risk           | tolerance=R |                | (w)      | = 1 00 | where     | R (w) = − u (cid:48) (cid:48) | ( w )     |                       |     |
|        |     |     |     |     |     |              |                 |             |                | T        |        |           | A                             |           | P rice (U.S. dollars) |     |
|        |     |     |     |     |     |              |                 |             |                |          | 1 R    | (w)       | u (cid:48) (                  | w )       |                       |     |
|        |     |     |     |     |     |              |                 |             |                |          | 2 A    |           |                               |           | 15                    |     |
| 900.00 |     |     |     |     |     |              |                 |             |                |          |        |           |                               |           | 14                    |     |
PNP
13
% Cash
| 800.00 |     |     |     |     |     |     |     |     |     |     |     |     |     |     | 12  | S&P 500 |
| ------ | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | ------- |
Equivalent Loss
U.S. T-Bill
| 700.00 |     |     |     |     |     |           |     | 11  |     |     |     |     |       |     | 11  |     |
| ------ | --- | --- | --- | --- | --- | --------- | --- | --- | --- | --- | --- | --- | ----- | --- | --- | --- |
|        |     |     |     |     |     | Nav Index |     | 10  |     |     |     |     | Means |     |     |     |
10
600.00
|          |     |     |     |     |     |     |     | 9   |     |     |     |     |     |     | 9   |     |
| -------- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
|          |     |     |     |     |     |     |     | 8   |     |     |     |     |     |     | 8   |     |
| x 500.00 |     |     |     |     |     |     |     | 7   |     |     |     |     |     |     |     |     |
| e        |     |     |     |     |     |     |     |     |     |     |     |     |     |     | 7   |     |
d
| I n400.00 |     |     |     |     |     |     |     | 6   |     |     |     |     |     |     | 6   |     |
| --------- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
|           |     |     |     |     |     |     |     | 5   |     |     |     |     |     |     | 5   |     |
300.00
|     |     |     |     |     |     |     |     | 4   |     |     |     |     |     |     | 4   |     |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
|     |     |     |     |     |     |     |     | 3   |     |     |     |     |     |     | 3   |     |
200.00
|     |     |     |     |     |     | S&P500 |     | 2   |     |     |     |     |     |     | 2   |     |
| --- | --- | --- | --- | --- | --- | ------ | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
V ar i a n c es
| 100.00 |     |     |     |     |     |     |     | 1   |     |     |     |     |                    |     |     |     |
| ------ | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | ------------------ | --- | --- | --- |
|        |     |     |     |     |     |     |     |     |     |     |     |     | C o v a r ia n ces |     | 1   |     |
0
| 0.00 |     |     |     |     |     |     |     | 0   | 0.05 |     | 0.10 | 0.15 | 0.20 |     | 0   |     |
| ---- | --- | --- | --- | --- | --- | --- | --- | --- | ---- | --- | ---- | ---- | ---- | --- | --- | --- |
Dec-0 1 ar-0 2 n-02 Sep-0 2 ec-02 Mar-0 3 n-03 Sep-0 3 ec-04 Mar-0 4 n-04 Sep-0 4 ec-0 4 ar-0 5 n-05 Sep-0 5 ec-05 Dec-06 Magnitude of error (k) 11/68 10/73 11/77 10/81 10/85 12/88
| M Ju |     | Ju  |     | Ju  | Ju  |     |     |     |     |     |     |     |     |     |     |     |
| ---- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
|      | D   |     | D   | D   | M   | D   |     |     |     |     |     |     |     |     |     |     |
Date
Figure 1: Mean Percentage Cash Equivalent Loss Due to Errors in Inputs.
SinceloghasR (w) = 1/w, whichisclosetozero, TheKellybetsmaybeexceedinglylarge
A
and risky for favorable bets. In MacLean, Thorp, Zhao and Ziemba (2009) in this section
of this volume, we present simulations of medium term Kelly, fractional Kelly and propor-
tional betting strategies. The results show that with favorable investment opportunities,
Kelly bettors attain large final wealth most of the time. But, because a long sequence
of bad scenario outcomes is possible, any strategy can lose substantially even if there are
many independent investment opportunities and the chance of losing at each investment
2

The Stochastic Programming Approach to Asset, Liability, and Wealth Management
|     |     | Figure 1.7. |     | Mean Percentage Cash-Equivalent  |     |     |     |     |     |
| --- | --- | ----------- | --- | -------------------------------- | --- | --- | --- | --- | --- |
Loss because of Errors in Inputs
Cash-Equivalent Loss (%)
11
10
9
8
7
6
5
4
3
2
1
0
|     |     |     | 0   |     | 0.05 | 0.10 | 0.15 | 0.20 |     |
| --- | --- | --- | --- | --- | ---- | ---- | ---- | ---- | --- |
Magnitude of Error (k)
|     |     |     |     | Means |     | Variances | Covariances |     |     |
| --- | --- | --- | --- | ----- | --- | --------- | ----------- | --- | --- |
Source: Based on data from Chopra and Ziemba (1993).
| Good and | bad properties |     |     |     |     |     |     | MacLean, | Thorp, Ziemba |
| -------- | -------------- | --- | --- | --- | --- | --- | --- | -------- | ------------- |
Figure 1.8. Average Turnover for Different Percentage Changes in Means,
Variances, and Covariances
Average Turnover (% per month)
50
|     | 40  |     |     |     | Means |     |     |     |     |
| --- | --- | --- | --- | --- | ----- | --- | --- | --- | --- |
30
Variances
20
Covariances
10
10
|     |     |     |     |     |     |     | 30 35 | 40 45 |     |
| --- | --- | --- | --- | --- | --- | --- | ----- | ----- | --- |
|     | 5   | 10  | 15  | 20  |     | 25  |       |       | 50  |
Change (%)
Source: Based on data from Chopra (1993).
Figure 2: Average turnover for different percentage changes in means, variances and co-
| variances. | Source: | Based | on data | from | Chopra |                                         | (1993) |     |     |
| ---------- | ------- | ----- | ------- | ---- | ------ | --------------------------------------- | ------ | --- | --- |
|            | 12      |       |         |      |        | ©2003, The Research Foundation of AIMR™ |        |     |     |
decision point is small. The Kelly and fractional Kelly rules, like all other rules, are never
| a sure | way of winning | for | a finite | sequence. |     |     |     |     |     |
| ------ | -------------- | --- | -------- | --------- | --- | --- | --- | --- | --- |
In Section 6 of this volume, we describe the use of the Kelly criterion in many applications
and by many great investors. Two of them, Keynes and Buffett, were long term investors
whose wealth paths were quite rocky but with good long term outcomes. Our analyses
suggest that Buffett seems to act similar to a fully Kelly bettor (subject to the constraint
of no borrowing) and Keynes like a 80% Kelly bettor with a negative power utility function
−w−0.25, see Ziemba (2003). See the wealth graphs reprinted in section 6 from Ziemba
(2005).
GraphssuchasFigure3showthatgrowthistradedoffforsecuritywiththeuseoffractional
Kelly strategies and negative power utility functions. Log maximizes the long run growth
rate. Utility functions such as positive power that bet more than Kelly have more risk and
lower growth. One of the properties shown below that is illustrated in the graph is that for
processes which are well approximated by continuous time, the growth rate becomes zero
| plus the | risk free rate | when | one | bets | exactly | twice | the Kelly | wager. |     |
| -------- | -------------- | ---- | --- | ---- | ------- | ----- | --------- | ------ | --- |
Hence it never pays to bet more than the Kelly strategy because then risk increases (lower
security) and growth decreases, so Kelly dominates all these strategies in geometric risk-
| return | or mean-variance |     | space. | See | Ziemba | (2009) | in this | volume. |     |
| ------ | ---------------- | --- | ------ | --- | ------ | ------ | ------- | ------- | --- |
As you exceed the Kelly bets more and more, risk increases and long term growth falls,
eventually becoming more and more negative. Long Term Capital is one of many real
3

6
| Good and | bad | properties |     |     |     |     |     | MacLean, | Thorp, Ziemba |     |
| -------- | --- | ---------- | --- | --- | --- | --- | --- | -------- | ------------- | --- |
Figure 2: Probability of doubling and quadrupling before halving and relative growth rates versus
fraction of wealth wagered for Blackjack (2% advantage, p=0.51 and q=0.49).
Source:  McLean and Ziemba (1999)
Figure 3: Probability of doubling and quadrupling before halving and relative growth
rates versus fraction of wealth wagered for Blackjack (2% advantage, p=0.51 and q=0.49).
| Source: | MacLean | and | Ziemba | (1999) |     |     |     |     |     |     |
| ------- | ------- | --- | ------ | ------ | --- | --- | --- | --- | --- | --- |
Table 3: Growth Rates Versus Probability of Doubling Before Halving for Blackjack
|     |     |     |     |     |     | Kelly Fraction |            | P[Doubling before |     | Relative    |
| --- | --- | --- | --- | --- | --- | -------------- | ---------- | ----------------- | --- | ----------- |
|     |     |     |     |     |     |                | of Current | Halving]          |     | Growth Rate |
world instances in which overbetting led to dWiseaasltther. See Ziemba and Ziemba (2007) for
|            |           |     |     |     |     | ì   | 0.1 | 0.999 |     | 0.19 |
| ---------- | --------- | --- | --- | --- | --- | --- | --- | ----- | --- | ---- |
| additional | examples. |     |     |     |     |     |     |       |     |      |
|            |           |     |     |     |     | |   | 0.2 | 0.998 |     | 0.36 |
maximRainzgineg in|vestors sh0.o3uld bet_Kelly l0e.s9s8. be_tting 0.51
| Thus long | term | growth |     |     |     |     |           | or   | We call     |      |
| --------- | ---- | ------ | --- | --- | --- | --- | --------- | ---- | ----------- | ---- |
|           |      |        |     | for |     | |   | 0.4 Safer | 0.94 | Less Growth | 0.64 |
less than Kelly “fractional Kelly,” which is simply a blend of Kelly and cash. Consider
|     |     |     |     | Blackjack |     | í   | 0.5 | 0.89 |     | 0.75 |
| --- | --- | --- | --- | --------- | --- | --- | --- | ---- | --- | ---- |
the negative power utility funTcetaimons δω| δ for δ <0.60. ThRisiskuiterility fun0c.8ti3on is coMncoarev Geroawntdh
0.84
when δ → 0 it converges to log utility.| As δ be0c.7omes mo_re negativ0e.,78the investor i_s less 0.91
î
|     |     |     |     |     |     |     | 0.8 | 0.74 |     | 0.96 |
| --- | --- | --- | --- | --- | --- | --- | --- | ---- | --- | ---- |
aggressive since his absolute Arrow-Pratt risk aversion index is also higher. For the case
|     |     |     |     |     |     |     | 0.9 | 0.70 |     | 0.99 |
| --- | --- | --- | --- | --- | --- | --- | --- | ---- | --- | ---- |
of a stationary lognormal process and a given δ f1o.0r utilityKeflulynction δw0.6 δ 7and α = 1/(1−δ)
1.00
between 0 and 1, they both will provide the sam1e.5optimal portfolio w0.5h6en α is invested in 0.75
|           |           |     |     | Overkill à |          |          | 2.0 | 0.50 |     | 0.00 |
| --------- | --------- | --- | --- | ---------- | -------- | -------- | --- | ---- | --- | ---- |
| the Kelly | portfolio | and | 1−α | is         | invested | in cash. |     |      |     |      |
Too Risky
This handy formula relating the coefficient of the negative power utility function to the
Source: MacLean and Ziemba (1999)
Kelly fraction is correct for lognormal investments and approximately correct for other
distributed assets; see MacLIne tahne ,neZxite tmwob caolaunmdns,L Ii w(i2ll0 d0is5c)u.ssF tohrreee xtoapmicsp: l geo,ohda alnfdK baedl lpyroipserδtie=s o−f t1he Kelly log strategy
and quarter Kelly is δ = −an3d. whSyo thiifs lyeod umew toa nwtorak wleitshs Laeng gMraecsLseivane opn aat thhrotuhgahn stuKdye lolfy frpacictikonaaln Kelly strategies and
appropriate δ. This formula investing using unpopular numbers in lotto games with low probabilities of success where the returns does not apply more generally. For example, for coin tossing,
| where | Pr(X = | 1) = | p, Pr(X | −1) | = q, | p+q | = 1, |     |     |     |
| ----- | ------ | ---- | ------- | --- | ---- | --- | ---- | --- | --- | --- |
are very large (this illustrates how bets can be very tiny) next month; and futures and commodity
|     |     |     |     |     |     | 1      | 1       |     |     |     |
| --- | --- | --- | --- | --- | --- | ------ | ------- | --- | --- | --- |
|     |     |     |     |     | p1− | δ −q1− | δ pα−qα |     |     |     |
f∗
|       |        |       |     |       | =        |        | =          |     |     |     |
| ----- | ------ | ----- | --- | ----- | -------- | ------ | ---------- | --- | --- | --- |
|       |        |       |     |       | δ        | 1      | 1 pα+qα    |     |     |     |
|       |        |       |     |       | p1−δ     | +q1−δ  |            |     |     |     |
|       | αf∗,   |       | f∗  |       | (cid:62) |        |            |     |     |     |
| which | is not | where |     | = p−q | 0        | is the | Kelly bet. |     |     |     |
4

| Good | and | bad properties |     |     |     |     |     | MacLean, | Thorp, Ziemba |
| ---- | --- | -------------- | --- | --- | --- | --- | --- | -------- | ------------- |
We now list these and other important Kelly criterion properties, updated from MacLean,
Ziemba and Blazenko (1992), MacLean and Ziemba(1999) and Ziemba and Ziemba (2007).
| See | also | Cover and  | Thomas | (2006, | chapter | 16). |     |     |     |
| --- | ---- | ---------- | ------ | ------ | ------- | ---- | --- | --- | --- |
| The | Good | Properties |        |        |         |      |     |     |     |
Good MaximizingElogXasymptoticallymaximizestherateofassetgrowth. SeeBreiman
|     | (1961), | Algoet | and | Cover (1988) |     |     |     |     |     |
| --- | ------- | ------ | --- | ------------ | --- | --- | --- | --- | --- |
Good The expected time to reach a preassigned goal A is asymptotically least as A in-
creases without limit with a strategy maximizing ElogX . See Breiman (1961),
N
|     | Algoet | and | Cover (1988), | Browne | (1997a) |     |     |     |     |
| --- | ------ | --- | ------------- | ------ | ------- | --- | --- | --- | --- |
Good Under fairly general conditions, maximizing ElogX also asymptotically maximizes
|     | median | logX. | See Ethier | (1987, | 2004, | 2010) |     |     |     |
| --- | ------ | ----- | ---------- | ------ | ----- | ----- | --- | --- | --- |
Good The ElogX bettor never risks ruin. See Hakansson and Miller (1975)
| Good | The | absolute | amount | bet is | monotone | increasing | in wealth. |     |     |
| ---- | --- | -------- | ------ | ------ | -------- | ---------- | ---------- | --- | --- |
Good The ElogX bettor has an optimal myopic policy. He does not have to consider prior
nor subsequent investment opportunities. This is a crucially important result for
practical use. Hakansson (1971) proved that the myopic policy obtains for dependent
investmentswiththelogutilityfunction. Forindependentinvestmentsandanypower
utility a myopic policy is optimal, see Mossin (1968). In fact past outcomes can be
taken into account by maximizing the conditional expected logarithm given the past
|     | (Algoet | and | Cover, | 1988) |     |     |     |     |     |
| --- | ------- | --- | ------ | ----- | --- | --- | --- | --- | --- |
Good Simulation studies show that the ElogX bettor’s fortune pulls ahead of other “es-
sentially different” strategies’ wealth for most reasonable-sized samples. Essentially
|     |     |     |     |     |     |     | g∗ (cid:62) | g∗  |     |
| --- | --- | --- | --- | --- | --- | --- | ----------- | --- | --- |
different has a limited meaning. For example g but −g = (cid:15) will not lead to
rapid separation if (cid:15) is small enough The key again is risk. See Bicksler and Thorp
(1973), Ziemba and Hausch (1986) and MacLean, Thorp, Zhao and Ziemba (2009)
|     | in  | this volume. | General | formulas | are | in Aucamp | (1993). |     |     |
| --- | --- | ------------ | ------- | -------- | --- | --------- | ------- | --- | --- |
Good If you wish to have higher security by trading it off for lower growth, then use
δwδ,
a negative power utility function, or fractional Kelly strategy. See MacLean,
Sanegre, Zhao and Ziemba (2004) reprinted in section 3, who show how to compute
the coefficent to stay above a growth path at discrete points in time with given prob-
ability or to be above a given drawdown with a certain confidence limit. MacLean,
Zhao and Ziemba (2009) add the feature that path violations are penalized with a
convex costfunction. Seealso Stutzer(2009) for arelated butdifferent model ofsuch
security.
5

| Good | and bad | properties |     |     |     | MacLean, | Thorp, Ziemba |
| ---- | ------- | ---------- | --- | --- | --- | -------- | ------------- |
|      |         |            |     |     |     | X∗       | X (cid:54)    |
Good Competitive optimality . Kelly gambling yields wealth such that E( ) 1,
X∗
for all other strategies X. This follows from the Kuhn Tucker conditions. Thus by
Markov’s inequality, Pr[X (cid:62) tX∗] (cid:54) 1, for t (cid:62) 1, and for all other induced wealths
t
x. Thus an opponent cannot outperform X∗ by a factor t with probability greater
1.
than This inequality can be improved when t = 1 by allowing fair randomization
t
U. Let U be drawn according to a uniform distribution over the interval [0,2], and
let U be independent of X∗. Then the result improves to Pr[X (cid:62) UX∗] (cid:54) 1 for
2
all portfolios X. Thus fairly randomizing one’s initial wealth and then investing it
according to the Kelly criterion, one obtains a wealth UX∗ that can only be beaten
half the time. Since a competing investor can use the same strategy, probability 1
2
is the best competitive performance one can expect. We see that Kelly gambling is
the heart of the solution of this two-person zero sum game of who ends up with the
most money. So we see that X∗ (actually UX∗) is competitively optimal in a single
|     | investment | period (Bell | and | Cover 1980, | 1988). |     |     |
| --- | ---------- | ------------ | --- | ----------- | ------ | --- | --- |
Good If X∗ is the wealth induced by the log optimal (Kelly) portfolio, then the expected
X (cid:54)
wealth ratio is no greater than one, i.e., E( ) 1, for the wealth X induced by any
X∗
|     | other portfolio | (Bell | and Cover, | 1980, | 1988). |     |     |
| --- | --------------- | ----- | ---------- | ----- | ------ | --- | --- |
(cid:2) 2k(cid:3)
Good SuperStPetersburg. AnycostcfortheStPetersburgrandomvariableX, Pr X = =
2−k, is acceptable. But the larger the cost c, the less wealth one should invest. The
|     | growth | rate G∗ of wealth | resulting | from | repeated such | investments | is  |
| --- | ------ | ----------------- | --------- | ---- | ------------- | ----------- | --- |
f
G∗
|     |     |     |     | = max               | Eln(1−f + | X), |     |
| --- | --- | --- | --- | ------------------- | --------- | --- | --- |
|     |     |     |     | 0(cid:54)f(cid:54)1 |           | c   |     |
Themaximizingf∗
|     | wheref | isthefractionofwealthinvested. |     |     |     | istheKellyproportion |     |
| --- | ------ | ------------------------------ | --- | --- | --- | -------------------- | --- |
(Cover and Bell, 1980). The Kelly fraction f∗ can be computed even for a super St
|     |     |     |     | (cid:104) | (cid:105) |     |     |
| --- | --- | --- | --- | --------- | --------- | --- | --- |
|     |     |     |     |           | 22k 2−k,  |     |     |
Petersburg random variable Pr Y = = k = 1,2,..., where ElnY = ∞,
|     | by maximizing | the relative | growth | rate |          |     |     |
| --- | ------------- | ------------ | ------ | ---- | -------- | --- | --- |
|     |               |              |        |      | 1−f + fY |     |     |
c
|     |     |     |     | max Eln             |         | .   |     |
| --- | --- | --- | --- | ------------------- | ------- | --- | --- |
|     |     |     |     | 0(cid:54)f(cid:54)1 | 1 + 1 Y |     |     |
2 2c
|     | This is | bounded for | all f in | [0,1]. |     |     |     |
| --- | ------- | ----------- | -------- | ------ | --- | --- | --- |
Now, although the exponential growth rate of wealth is infinite for all proportions f
and it seems that all f ∈ [0,1] are equally good, the maximizing f∗ in the previous
equation guarantees that the f∗ portfolio will asymptotically exponentially outper-
form any other portfolio f ∈ [0,1]. Both investors’ wealth have super exponential
f∗
growth, but the investor will exponentially outperform any other essentially dif-
|     | ferent investor. |     |     |     |     |     |     |
| --- | ---------------- | --- | --- | --- | --- | --- | --- |
6

| Good | and bad        | properties |     |     |     |     | MacLean, | Thorp, Ziemba |
| ---- | -------------- | ---------- | --- | --- | --- | --- | -------- | ------------- |
| The  | Bad Properties |            |     |     |     |     |          |               |
Bad The bets may be a large fraction of current wealth when the wager is favorable and
the risk of loss is very small. For one such example, see Ziemba and Hausch (1986;
159-160). There, in the inaugural 1984 Breeders Cup Classic $3 million race, the
optimal fractional wager, using the Dr Z place and show system using the win odds
as the probability of winning, on the 3-5 shot Slew of Gold was 64%. (See also
the 74% future bet on the January effect in MacLean, Ziemba and Blazenko (1992)
reprinted in this volume). Thorp and Ziemba actually made this place and show bet
and won with a low fractional Kelly wager. Slew finished third but the second place
horse Gate Dancer was disqualified and placed third. Wild Again won this race; the
|     | first great | victory | by the | masterful | jockey | Pat Day. |     |     |
| --- | ----------- | ------- | ------ | --------- | ------ | -------- | --- | --- |
Bad For coin tossing, any fixed fraction strategy has the property that if the number of
wins equals the number of losses then the bettor is behind. For n wins and n losses
|     | and initial | wealth | W we | have W | = W | (1−f2)n. |     |     |
| --- | ----------- | ------ | ---- | ------ | --- | -------- | --- | --- |
|     |             |        | 0    |        | 2n  | 0        |     |     |
Bad Theunweightedaveragerateofreturnconvergestohalfthearithmeticrateofreturn.
Thus you may regularly win less than you expect. This is a consequence of weighting
equally rather than by size of the wager. See Ethier and Tavar´e (1983) and Griffin
(1985).
Some Observations
• For an i.i.d. process and a myopic policy, which results from maximizing expected
utilityincasetheutilityfunctionislogoranegativepower,theresultisfixedfraction
|     | betting, | hence | fractional | Kelly includes |     | all these policies. |     |     |
| --- | -------- | ----- | ---------- | -------------- | --- | ------------------- | --- | --- |
• Abettingstrategyis“essentiallydifferent”fromKellyifS ≡ (cid:80)n Elog(1+f∗X )−
|     |     |     |     |     |     |     | n i=1 | i i |
| --- | --- | --- | --- | --- | --- | --- | ----- | --- |
(cid:80)n
Elog(1 + f X ) tends to infinity as n increases. The sequence {f∗} denotes
|     | i=1 |     | i i |     |     |     |     | i   |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
the Kelly betting fractions and the sequence {f } denotes the corresponding betting
i
|     | fractions | for | the essentially | different | strategy. |     |     |     |
| --- | --------- | --- | --------------- | --------- | --------- | --- | --- | --- |
• TheKellyportfoliodoesnotnecessarilylieontheefficientfrontierinamean-variance
|     | model | (Thorp, | 1971). |     |     |     |     |     |
| --- | ----- | ------- | ------ | --- | --- | --- | --- | --- |
• Despite its superior long-run growth properties, Kelly, like any other strategy, can
haveapoorreturnoutcome. Forexample,making700wagersallofwhichhavea14%
advantage, the least of which has a 19% chance of winning can turn $1000 into $18.
But with full Kelly 16.6% of the time $1000 turns into at least $100,000, see Ziemba
and Hausch (1996). Half Kelly does not help much as $1000 can become $145 and
the growth is much lower with only $100,000 plus final wealth 0.1% of the time. For
7

Good and bad properties MacLean, Thorp, Ziemba
more such calculations, see Bicksler and Thorp (1973) and MacLean, Thorp, Zhao
and Ziemba (2009) in this volume.
• Fallacy: If maximizing ElogX almost certainly leads to a better outcome then
N
the expected utility of its outcome exceeds that of any other rule provided N is
sufficiently large. Counterexample: u(x) = x,1/2 < p < 1, Bernoulli trials f = 1
maximizes EU(x) but f = 2p−1 < 1 maximizes ElogX . See Samuelson (1971)
N
and Thorp (1971, 2006).
• It can take a long time for any strategy, including Kelly, to dominate an essentially
different strategy. For instance, in continuous time with a geometric Wiener process,
suppose µ = 20%, µ = 10%, σ = σ = 10%. Then in five years A is ahead of
α β α β
B with 95% confidence. But if σ = 20%,σ = 10% with the same means, it takes
α β
157 years for A to beat B with 95% confidence. As another example, in coin tossing
suppose game A has an edge of 1.0% and game B 1.1%. It takes two million trials to
have an 84% chance that game A dominates game B, see Thorp (2006).
The theory and practical application of the Kelly criterion is straightforward when the
underlying probability distributions are fairly accurately known. However, in investment
applications this is usually not the case. Realized future equity returns may be very differ-
ent from what one would expect using estimates based on historical returns. Consequently
practitioners who wish to protect capital above all, sharply reduce risk as their drawdown
increases.
ProspectiveusersoftheKellyCriterioncancheckourlistofgoodproperties,badproperties
and observations to test whether Kelly is well suited to their intended application. Given
the extreme sensitivity of Elog calculations to errors in mean estimates, these estimates
must be accurate and to be on the safe side,the size of the wagers should be reduced.
For long term compounders, the good properties dominate the bad properties of the Kelly
criterion. But the bad properties may dampen the enthusiasm of naive prospective users
of the Kelly criterion. The Kelly and fractional Kelly strategies are very useful if applied
carefully with good data input and proper financial engineering risk control.
Appendix
In continuous time, with a geometric Wiener process, betting exactly double the Kelly
criterion amount leads to a growth rate equal to the risk free rate. This result is due
to Thorp (1997), Stutzer (1998) and Janacek (1998) and possibly others. The following
simple proof, under the further assumption of the Capital Asset Pricing Model, is due to
Harry Markowitz and appears in Ziemba (2003).
8

| Good and      | bad  | properties |     |     |     |     |     |     | MacLean, | Thorp, Ziemba |
| ------------- | ---- | ---------- | --- | --- | --- | --- | --- | --- | -------- | ------------- |
| In continuous | time |            |     |     |     |     |     |     |          |               |
1
|     |     |     |     |     | g   | = E − | V   |     |     |     |
| --- | --- | --- | --- | --- | --- | ----- | --- | --- | --- | --- |
|     |     |     |     |     | p   | p     | 2 p |     |     |     |
E , V , g are the portfolio expected return, variance and expected log, respectively. In
| p p | p   |     |     |     |     |     |     |     |     |     |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
the CAPM
|     |     |     |     | E   | = r | +(E   | −r )X |     |     |     |
| --- | --- | --- | --- | --- | --- | ----- | ----- | --- | --- | --- |
|     |     |     |     |     | p   | o M   | 0     |     |     |     |
|     |     |     |     |     |     | σ2 X2 |       |     |     |     |
|     |     |     |     |     | V   | =     |       |     |     |     |
|     |     |     |     |     |     | p M   |       |     |     |     |
where X is the portfolio weight and r is the risk free rate. Collecting terms and setting
0
| the derivative | of  | g to | zero yields |     |     |     |     |     |     |     |
| -------------- | --- | ---- | ----------- | --- | --- | --- | --- | --- | --- | --- |
p
|       |                |       |     |      | X =     | (E −r  | )/σ2 |     |     |     |
| ----- | -------------- | ----- | --- | ---- | ------- | ------ | ---- | --- | --- | --- |
|       |                |       |     |      |         | M      | 0 M  |     |     |     |
| which | is the optimal | Kelly | bet | with | optimal | growth | rate |     |     |     |
1
|     |     |     | g∗ = | r +(E | −r  | )2− | [(E r | )/σ2 | ]2σ2 |     |
| --- | --- | --- | ---- | ----- | --- | --- | ----- | ---- | ---- | --- |
|     |     |     |      | 0     | M   | 0 2 | M     | 0 M  | M    |     |
1
|     |     |     |         |     |     | )2/σ2 |     | )2/σ2 |     |     |
| --- | --- | --- | ------- | --- | --- | ----- | --- | ----- | --- | --- |
|     |     |     | = r +(E |     | −r  | −     | (E  | −r    |     |     |
|     |     |     | 0       | M   | 0   | M     | 2 M | 0     | M   |     |
1
]2.
|     |     |     |     | = r 0 | + [(E | −M −r))/σ |     | M   |     |     |
| --- | --- | --- | --- | ----- | ----- | --------- | --- | --- | --- | --- |
2
| Substituting | double | Kelly, | namely |     | Y = | 2X for X | above | into |     |     |
| ------------ | ------ | ------ | ------ | --- | --- | -------- | ----- | ---- | --- | --- |
1
σ2 Y2
|                 |     |        |     | g = r | +(E | −r )Y | −   |     |     |     |
| --------------- | --- | ------ | --- | ----- | --- | ----- | --- | --- | --- | --- |
|                 |     |        |     | p     | 0   | M 0   | 2   | M   |     |     |
| and simplifying |     | yields |     |       |     |       |     |     |     |     |
4
|       |            | g −r | =     | 2(E | −r )2/σ2 | −   | (E  | −r )2/σ2 | = 0. |     |
| ----- | ---------- | ---- | ----- | --- | -------- | --- | --- | -------- | ---- | --- |
|       |            | 0    | 0     | M   | 0        | M   | 2 M | 0        | M    |     |
| Hence | g = r when | Y    | = 2S. |     |          |     |     |          |      |     |
|       | 0 0        |      |       |     |          |     |     |          |      |     |
TheCAPMassumptionisnotneeded. Foramoregeneralproofandillustration, seeThorp
(2006).
9

| Good | and bad | properties |     |     |     |     | MacLean, | Thorp, Ziemba |
| ---- | ------- | ---------- | --- | --- | --- | --- | -------- | ------------- |
References
Algoet, P. H. and T. Cover (1988). Asymptotic optimality and asymptotic equipartition
properties of log-optimum investment. Annals of Probability 16(2), 876–898.
Aucamp, D. (1993). On the extensive number of plays to achieve superior performance
with the geometric mean strategy. Management Science 39, 1163–1172.
Bell, R. M. and T. M. Cover (1980). Competitive optimality of logarithmic investment.
|     | Math of | Operations | Research |     | 5, 161–166. |     |     |     |
| --- | ------- | ---------- | -------- | --- | ----------- | --- | --- | --- |
Bell, R. M. and T. M. Cover (1988). Game-theoretic optimal portfolios. Management
|     | Science | 34(6), 724–733. |     |     |     |     |     |     |
| --- | ------- | --------------- | --- | --- | --- | --- | --- | --- |
Bicksler, J. L. and E. O. Thorp (1973). The capital growth model: an empirical investi-
|     | gation. | Journal | of Financial |     | and Quantitative | Analysis | 8(2), 273–287. |     |
| --- | ------- | ------- | ------------ | --- | ---------------- | -------- | -------------- | --- |
Breiman, L. (1961). Optimal gambling system for favorable games. Proceedings of the
4th Berkeley Symposium on Mathematical Statistics and Probability 1, 63–8.
Browne, S. (1997). Survival and growth with a fixed liability: optimal portfolios in
|     | continuous | time. | Math | of Operations | Research | 22, 468–493. |     |     |
| --- | ---------- | ----- | ---- | ------------- | -------- | ------------ | --- | --- |
Chopra, V. K. (1993). Improving optimization. Journal of Investing 2(3), 51–59.
Chopra, V. K. and W. T. Ziemba (1993). The effect of errors in mean, variance and co-
variance estimates on optimal portfolio choice. Journal of Portfolio Management 19,
6–11.
Cover, T. and Thomas (2006). Elements of Information Theory (2 ed.).
Ethier, S. (1987). The proportional bettor’s fortune. Proceedings 7th International Con-
ference on Gambling and Risk Taking, Department of Economics, University of
|     | Nevada, | Reno. |     |     |     |     |     |     |
| --- | ------- | ----- | --- | --- | --- | --- | --- | --- |
Ethier, S. (2004). The Kelly system maximizes median fortune. Journal of Applied Prob-
|     | ability | 41, 1230–1236. |     |     |     |     |     |     |
| --- | ------- | -------------- | --- | --- | --- | --- | --- | --- |
Ethier, S. (2010). The Doctrine of Chances: Probabilistic Aspects of Gambling. Springer.
Ethier, S. and S. Tavar´e (1983). The proportional bettor’s return on investment. Journal
|     | of Applied | Probability |     | 20, 563–573. |     |     |     |     |
| --- | ---------- | ----------- | --- | ------------ | --- | --- | --- | --- |
Finkelstein, M. and R. Whitley (1981). Optimal strategies for repeated games. Advanced
|     | Applied | Probability | 13, | 415–428. |     |     |     |     |
| --- | ------- | ----------- | --- | -------- | --- | --- | --- | --- |
Griffin, P. (1985). Different measures of win rates for optimal proportional betting.
|     | Management | Science |     | 30, 1540–1547. |     |     |     |     |
| --- | ---------- | ------- | --- | -------------- | --- | --- | --- | --- |
Hakansson, N. H. (1971). On optimal myopic portfolio policies with and without serial
|     | correlation. | Journal | of  | Business | 44, 324–334. |     |     |     |
| --- | ------------ | ------- | --- | -------- | ------------ | --- | --- | --- |
Hakansson, N. H. and B. Miller (1975). Compound-return mean-variance efficient port-
|     | folios never | risk | ruin. | Management | Science | 22, 391–400. |     |     |
| --- | ------------ | ---- | ----- | ---------- | ------- | ------------ | --- | --- |
Janacek, K. (1998). Optimal growth in gambling and investing. M.Sc. Thesis, Charles
|     | University, | Prague. |     |     |     |     |     |     |
| --- | ----------- | ------- | --- | --- | --- | --- | --- | --- |
Kallberg, J. G. and W. T. Ziemba (1981). Remarks on optimal portfolio selection. In
G. Bamberg and . Opitz (Eds.), Methods of Operations Research, Oelgeschlager,
10

| Good | and bad | properties       |     |      |     |       |     | MacLean, | Thorp, Ziemba |
| ---- | ------- | ---------------- | --- | ---- | --- | ----- | --- | -------- | ------------- |
|      | Volume  | 44, pp. 507–520. |     | Gunn | and | Hain. |     |          |               |
Kallberg, J. G. and W. T. Ziemba (1984). Mis-specifications in portfolio selection prob-
lems. In G. Bamberg and K. Spremann (Eds.), Risk and Capital, pp. 74–87. Springer
|     | Verlag, | New York. |     |     |     |     |     |     |     |
| --- | ------- | --------- | --- | --- | --- | --- | --- | --- | --- |
MacLean, L., R. Sanegre, Y. Zhao, and W. T. g (2004). Capital growth with security.
|     | Journal | of Economic | Dynamics |     | and | Control | reprinted | in this volume. |     |
| --- | ------- | ----------- | -------- | --- | --- | ------- | --------- | --------------- | --- |
MacLean,L.,E.O.Thorp,Y.Zhao,andW.T.Ziemba(2009).Mediumtermsimulations
|     | of Kelly | and fractional | Kelly | strategies. |     | this | volume. |     |     |
| --- | -------- | -------------- | ----- | ----------- | --- | ---- | ------- | --- | --- |
MacLean, L. and W. T. Ziemba (1999). Growth versus security tradeoffs in dynamic
|     | investment | analysis. | Annals | of  | Operations |     | Research | 85, 193–227. |     |
| --- | ---------- | --------- | ------ | --- | ---------- | --- | -------- | ------------ | --- |
MacLean,L.,W.T.Ziemba,andG.Blazenko(1992).Growthversussecurityindynamic
|     | investment | analysis. | Management |     | Science |     | 38, 1562–85. |     |     |
| --- | ---------- | --------- | ---------- | --- | ------- | --- | ------------ | --- | --- |
MacLean,L.,W.T.Ziemba,andLi(2005).Timetowealthgoalsincapitalaccumulation
and the optimal trade-off of growth versus security. Quantitative Finance 5(4), 343–
357.
MacLean,L.C.,Y.Zhao,andW.T.Ziemba(2009).Optimalcapitalgrowthwithconvex
|     | loss penalties. | Working | Paper,. |     | Dalhousie |     | University, | February. |     |
| --- | --------------- | ------- | ------- | --- | --------- | --- | ----------- | --------- | --- |
Mossin, J. (1968). Optimal multiperiod portfolio policies. Journal of Business 41, 215–
229.
Samuelson,P.A.(1971).Thefallacyofmaximizingthegeometricmeaninlongsequences
of investing or gambling. Proceedings National Academy of Science 68, 2493–2496.
Stutzer, M.(2009).Ongrowthoptimalityversussecurityagainstunderperformance.this
|     | volume, | 19 pages. |     |     |     |     |     |     |     |
| --- | ------- | --------- | --- | --- | --- | --- | --- | --- | --- |
Thorp,E.O.(1971).Portfoliochoiceandthe Kellycriterion.Proceedings of the Business
and Economics Section of the American Statistical Association, 215–224.
Thorp, E. O. (2006). The Kelly criterion in blackjack, sports betting and the stock
market. In S. A. Zenios and W. T. Ziemba (Eds.), Handbook of asset and liability
|     | management, | Handbooks |     | in Finance, |     | pp. 385–428. |     | North Holland. |     |
| --- | ----------- | --------- | --- | ----------- | --- | ------------ | --- | -------------- | --- |
Ziemba, R. E. S. and W. T. Ziemba (2007). Scenarios for Risk Management and Global
|     | Investment | Strategies. | Wiley. |     |     |     |     |     |     |
| --- | ---------- | ----------- | ------ | --- | --- | --- | --- | --- | --- |
Ziemba, W. T. (2003). The stochastic programming approach to asset liability and wealth
|     | management. | AIMR, | Charlottesville, |     |     | VA. |     |     |     |
| --- | ----------- | ----- | ---------------- | --- | --- | --- | --- | --- | --- |
Ziemba, W. T. (2005). The symmetric downside risk Sharpe ratio and the evaluation of
great investors and speculators. Journal of Portfolio Management Fall, 108–122.
Ziemba, W. T. (2009). Utility theory for growth versus security. Working Paper.
Ziemba, W. T. and D. B. Hausch (1986). Betting at the Racetrack. Dr. Z. Investments,
|     | San Luis | Obispo, | CA. |     |     |     |     |     |     |
| --- | -------- | ------- | --- | --- | --- | --- | --- | --- | --- |
11
