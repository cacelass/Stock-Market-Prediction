| Combining       |       | historical |              | data         | and   |               |        |
| --------------- | ----- | ---------- | ------------ | ------------ | ----- | ------------- | ------ |
| bookmakers’odds |       |            |              | in modelling |       | football      | scores |
| Leonardo        | Egidi |            | 1, Francesco |              | Pauli | 2, and Nicola |        |
| Torelli         | 2     |            |              |              |       |               |        |
8102 beF 42  ]PA.tats[  1v84880.2081:viXra
1 Dipartimento di Scienze Statistiche, Universit`a degli Studi di Padova, Padova, Italy
2 Dipartimento di Scienze Economiche, Aziendali, Matematiche e Statistiche ‘Bruno
| de Finetti’, | Universit`a |     | degli Studi | di Trieste, | Trieste, | Italy |     |
| ------------ | ----------- | --- | ----------- | ----------- | -------- | ----- | --- |
Address for correspondence: LeonardoEgidi,DipartimentodiScienzeStatistiche,
Universita` degli Studi di Padova, Padova, Via C. Battisti, 241 - 35121 Padova, Italy.
| E-mail: egidi@stat.unipd.it. |         |           |     |     |     |     |     |
| ---------------------------- | ------- | --------- | --- | --- | --- | --- | --- |
| Phone: (+39)                 | 049     | 827 4174. |     |     |     |     |     |
| Fax: (+1)                    | 999 888 | 666.      |     |     |     |     |     |
Abstract: Modelling football outcomes has gained increasing attention, in large
partduetothepotentialformakingsubstantialprofits. Despitethestrongconnection
existing between football models and the bookmakers’ betting odds, no authors have
used the latter for improving the fit and the predictive accuracy of these models.
We have developed a hierarchical Bayesian Poisson model in which the scoring rates
of the teams are convex combinations of parameters estimated from historical data
and the additional source of the betting odds. We apply our analysis to a nine-year

2 Egidi et al.
dataset of the most popular European leagues in order to predict match outcomes for
their tenth seasons. In this paper, we provide numerical and graphical checks for our
model.
Key words: Bayesian Poisson model; betting odd; football prediction; historical
results; model checks
1 Introduction
In recent years, the challenge of modelling football outcomes has gained attention,
in large part due to the potential for making substantial profits in betting markets.
According to the current literature, this task may be achieved by adopting two dif-
ferent modelling strategies: the direct models, for the number of goals scored by two
competing teams; and the indirect models, for estimating the probablility of the cat-
egorical outcome of a win, a draw, or a loss, which will hereafter be referred to as a
three-way process.
The basic assumption of the direct models is that the number of goals scored by
the two teams follow two Poisson distributions. Their dependence structure and the
specification of their parameters are the other most relevant assumptions, according
to the literature. The scores’ dependence issue is, in fact, the subject of much de-
bate, and the discussion cannot yet be concluded. As one of the first contributors
to the modelling of football scores, Maher (1982) used two conditionally independent
Poisson distributions, one for the goals scored by the home team, and another for the
away team. Dixon and Coles (1997) expanded upon Maher’s work and extended his

Modelling football scores 3
model, introducing a parametric dependence between the scores. This also represents
the justification for the bivariate Poisson model, introduced in Karlis and Ntzoufras
(2003) in a frequentist perspective, and in Ntzoufras (2011) under a Bayesian per-
spective. On the other hand, Baio and Blangiardo (2010) assume the conditional
independence within hierarchical Bayesian models, on the grounds that the correla-
tion of the goals is already taken into account by the hierarchical structure. Similarly,
Groll and Abedieh (2013) and Groll et al. (2015) show that, up to a certain amount,
the scores’ dependence on two competing teams may be explained by the inclusion of
some specific teams’ covariates in the linear predictors. However, Dixon and Robin-
son (1998) note that modelling the dependence along a single match is possible: in
such a case, a temporal structure in the 90 minutes is required.
The second common assumption is the inclusion in the models of some teams’ effects
to describe the attack and the defence strengths of the competing teams. Generally,
they are used for modelling the scoring rate of a given team, and in much of the
aforementioned literature they do not vary over time. Of course, this is a major lim-
itation of these models. Dixon and Coles (1997) tried to overcome this problem by
downweighting the likelihood exponentially over time in order to reduce the impact
of matches far from the current time of evaluation. However, over the last 10 years
the advent of some dynamic models allowed these teams’ effects to vary over the sea-
son, and to have a temporal structure. The independent Poisson model proposed by
Maher (1982) has been extended to a Bayesian dynamic independent model, where
the evolution structure is based on continuous time (Rue and Salvesen, 2000), or is
specified for discrete times, such as a random walk for both the attack and defence
parameters (Owen, 2011). Instead the non-dynamic bivariate Poisson model is ex-
tended in Koopman and Lit (2015) and Koopman et al. (2017), and is expressed as

4 Egidi et al.
a state space model where the teams’ effects vary in function of a state vector.
For our purposes, the scores’ dependence assumption may be relaxed, and in this
paper we adopt a conditional independence assumption. From a purely conceptual
point of view, we have several reasons for adopting two independent Poisson: (i) as
discussed by Baio and Blangiardo (2010), assuming two conditionally independent
Poisson hierarchical Bayesian models implicitely allows for correlation, since the ob-
servable variables are mixed at an upper level; (ii) as noted by McHale and Scarf
(2011), there is empirical evidence that goals of two teams in seasonal leagues display
only slightly positive correlation, or no correlation at all, whereas goals are negatively
correlated for national teams; (iii) bivariate Poisson models (Karlis and Ntzoufras,
2003), which represent the most typical choice for modelling correlation, only allow
for non-negative correlation. Moreover, the independence assumption allows for a
simpler formulation for the likelihood function and simplifies the inclusion of the
bookmakers’ odds in our model. Concerning the dynamic assumption of the teams’-
specific effects, we use an autoregressive model by centring the effect of seasonal time
τ at the lagged effect in τ −1, plus a fixed effect.
Whatever the choices for the two assumptions discussed above, the model proposed
in this context was built with both a descriptive and a predictive goal, and its pa-
rameters’ estimates/model probabilities were often used for building efficient betting
strategies (Dixon and Coles, 1997; Londono and Hassan, 2015). In fact, the well
known expression ‘beating the bookmakers’ is often considered a mantra for who-
ever tries to predict football—or more generally, sports—results. As mentioned by
Dixon and Coles (1997), to win money from the bookmakers requires a determina-
tion of probabilities, which is sufficiently more accurate than those obtained from the

Modelling football scores 5
odds. On the other hand, it is empirically known that betting odds are the most
ˇ
accurate source of information for forecasting sports performances (Strumbelj, 2014).
However, at least two issues deserve a deep analysis: how to determine probability
forecasts from the raw betting odds, and how to use this source of information within
a forecasting model (e.g., to predict the number of goals). Concerning the first point,
it is well known that the betting odds do not correspond to probabilities; in fact,
to make a profit, bookmakers set unfair odds, and they have a ‘take’ of 5-10%. In
order to derive a set of coherent probabilities from these odds, many researchers have
used the basic normalization procedure, by normalising the inverse odds up to their
sum. Alternatively, Forrest et al. (2005) and Forrest and Simmons (2002) propose
a regression model-based approach, modelling the betting probabilities through an
ˇ
historical set of betting odds and match outcomes. But, Strumbelj (2014) shows that
Shin’s procedure (Shin, 1991, 1993) gives the best results overall, being preferable
both to the basic normalisation and regression approaches. Concerning the second
issue, a small amount of literature focused on using the existing betting odds as part
of a statistical model for improving the predictive accuracy and the model fit. Lon-
dono and Hassan (2015) used the betting odds for eliciting the hyperparameters of a
Dirichlet distribution, and then updated them based on observations of the categori-
cal three-way process. No researcher has tried to implement a similar strategy within
the framework of the direct models.
In this paper we try to fill the gap, creating a bridge between the betting odds and
betting probabilities on one hand and the statistical modelling of the scores. Once
we transform the inverse betting odds into probabilities, we will develop a procedure
to (i) infer from these the implicit scoring intensities, according to the bookmakers,
and (ii) use these implicit intensities directly in the conditionally independent Poisson

6 Egidi et al.
model for the scores, within a Bayesian perspective. We are interested in both the
estimation of the models parameters, and in the prediction of a new set of matches.
Intuitively, the latter task is much more difficult than the former, since football is
intrinsically noisy and hardly predictable. However, we believe that combining the
betting odds with an historical set of data on match results may give predictions that
are more accurate than those obtained from a single source of information.
In Section 2 we introduce two methods, proposed by the current literature, for trans-
forming the three-way betting odds favoured by bookmakers into probabilities. In
Section 3, we introduce the full model, along with the implicit scoring rates. The
results and predictive accuracy of the model on the top four European leagues—
Bundesliga, Premier League, La Liga and Serie A—are presented in Section 4, and
are summarised through posterior probabilities and graphical checks. Some profitable
betting strategies are briefly presented in Section 5. Section 6 concludes our analysis.
2 Transforming the betting odds into probabilities
The connection between betting odds and probabilities has been broadly investigated
over the last decades. Before proceeding, we will introduce the formal definition of
odd and the related notation we are going to use throughout the rest of the paper.
The odds of any given event are usually specified as the amount of money we would
win if we bet one unit on that event. Thus, the odd 2.5 corresponds to 2.5 euro
(or pounds) we would win betting 1 euro. The inverse odd—usually denoted as
1:2.5—corresponds to the unfair probability associated to that event. In fact, as
is widely known, the betting odds do not correspond to probabilities: the sum of
the inverse odds for a single match needs to be greater than one (Dixon and Coles,

Modelling football scores 7
1997) in order to guarantee the bookmakers’ profit. Here, O = {o ,o ,o },
m Win Draw Loss
Π = (π ,π ,π ), and ∆ = {‘Win’,‘Draw’,‘Loss’} denote the vector of the
m Win Draw Loss m
inverse betting odds, the vector of the estimated betting probabilities, and the set of
the three-way possible results for the m-th game, respectively.
There is empirical evidence that the betting odds are the most accurate available
ˇ
source of probability forecasts for sports (Strumbelj, 2014); in other words, forecasts
based on odds-probabilities have been shown to be better, or at least as good as,
statistical models, which use sport-specific predictors and/or expert tipsters.
However, some issues remain open. Among these is a strong debate over which
method to use for inferring a set of probabilities from the raw betting odds. We
can transform them into probabilities by using the two procedures proposed in the
literature: the basic normalisation—dividing the inverse odds by the booksum, i.e.
ˇ
the sum of the inverse betting odds, as broadly explained in Strumbelj (2014)—and
ˇ
Shin’s procedure described in Shin (1991, 1993). Strumbelj (2014), Cain et al. (2002,
2003), and Smith et al. (2009) show that Shin’s probabilities improve over the basic
ˇ
normalisation: in Strumbelj (2014) this result has been achieved by the application
of the Ranked Probability Score (RPS) (Epstein, 1969), which may be defined as a
discrepancy measure between the probability of a three-way process outcome and the
actual outcome.
In this paper we will not focus focus on comparing these two procedures; rather, we
areinterestedinusingtheprobabilitiesderivedfromeachforstatisticalandprediction
purposes, as will become clearer in later sections.

| 8 Egidi et al. |     |     |     |     |     |
| -------------- | --- | --- | --- | --- | --- |
(A) Basic normalisation
o
i
|     |     | π   | = , i ∈ ∆ , |     | (2.1) |
| --- | --- | --- | ----------- | --- | ----- |
|     |     | i   | β m         |     |       |
where β = (cid:80) o is the so called booksum (Strumbelj, ˇ 2014). The method has
i
i
| gained a great | popularity | due to | its simplicity. |     |     |
| -------------- | ---------- | ------ | --------------- | --- | --- |
(B) Shin’s procedure
In the model proposed by Shin (1993), the bookmakers specify their odds in
order to maximise their expected profit in a market with uninformed bettors
and insider traders. The latter are those particular actors who, due to superior
information, are assumed to already know the outcome of a given event—e.g.
football match, horse race, etc.—before the event takes place. Their contribu-
tion in the global betting volume is quantified by the percentage z. Jullien et al.
(1994) used Shin’s model to explicitly work out the expression for the betting
probabilities:
(cid:113)
o2
|     |     | z2 +4(1−z) | i −z |     |     |
| --- | --- | ---------- | ---- | --- | --- |
(cid:80) oi
|     | π(z) | =   | i   | , i ∈ ∆ , | (2.2) |
| --- | ---- | --- | --- | --------- | ----- |
|     |      | i   |     | m         |       |
2(1−z)
(cid:80)3
so that π(z) = 1. The current literature refers to these as Shin’s proba-
i=1 i
bilities. The formula above is a function depending on the insider trading rate
z, which Jullien et al. (1994) suggested should be estimated by nonlinear least
| squares as: |     |     |     |     |     |
| ----------- | --- | --- | --- | --- | --- |
3
(cid:88)
|     |     | Argmin{ | π(z) −1}. |     |     |
| --- | --- | ------- | --------- | --- | --- |
i
z
i=1
The value here obtained may be defined as the minimum rate of insider traders
that yields probabilities corresponding to the vector of inverse betting odds O.

Modelling football scores 9
1.00
0 0 0 . . . 2 5 7 5 0 5 llllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllll l lllllllll l lllllllllllllllllllllllllll llllllllllllll ll llllllllllllllllllllllllllllllllllllllllllll l lllllllllllll l llllllllllllllllllllllllllllllllllll l llllllllllllllllllllllll l lllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllll lllllllllllllllllllllllllllllllllllll l lllllllllllllllllllllllllll llllllllllllllllll l llllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllll l lllllllllllllllllllllllllllllllllllllllll l lllll l lllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllll l lllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllll l lllllllllllllllllllllllllll lllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllll lllll llll llllll lllllll lllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllll ll lllll llllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllll l lllllllllllllllllllll l llllllllllllllll l lll l lllllllll lll l lllllllllllll llllllllllllllllllllllllllllllllllllllllllllllllllll l lllllllllllllllllllllll llllllll llllllllllllllllll l llllllllllllllllllllll lll l llllllllllllllllllllll lllllllll llllllllllllll lllllllllllllllllll llllllll l l llllllllllllllll lllllllllllllllllllllllllllll llllllllll llllllllllllll ll lllllllllll l ll l l l ll ll ll l l llllllllllll lllll llllllll lllllllllll l llllll ll l llll ll lll l ll lllllll lllllllll l ll l l lllll l llll l l llllll l lllll l lllllllll lllll l l l l l l l lllllllll ll lllll l l lll l lll lll l llll l l l lllllll llllll ll l l l ll lll l lll l llll ll llll llll lll llll l lll l llll l llllll l ll l l ll l lllll llll l llllllll l lll l l ll l l ll l ll l l l ll l ll l lllllll llll l lll llll llll l l l ll ll l l l l ll l l llllllllllllll ll llllll ll ll l l l llllll l l l llll l l lllll ll ll l lll llll l ll llll l lll ll lllll l l llllll l llllll l l ll l l l ll l lll l ll l ll l lll llllll l ll l llll l lllll l lll l ll l lll l l l llllllll l ll lllll l l llllll l l l lll l lllll l lll l lll l ll ll llllll l l l lll l l l l l l l l ll lll l llllll l l ll lllllll l llll lll l l lllll l l ll l llllllllllllllllllllll l l ll l lllll l l l l l l l ll l lll l lll lllll lllll ll l llll lll l l ll l l l l l ll l l ll lll l l l llll ll llllllllllllllll l l l l lll l lll llllll l llllll l lll l llllllll l lll l l ll lllll l ll lllllll l l lll lllllll l l ll l ll llllll ll l llll ll lllllllll l lllllll llllllllll l ll l lllllllllllllllllllllllllllllll l llllllllllllllllllll l l ll l l lllll l llllllllllllllllllllllllllllll lllllllllllll l lllllllllllllll lll l
lllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllll
llllllllllllllllllllllllllll
0.00
0.00 0.25 0.50 0.75 1.00
Shin probabilities
seitilibaborp cisaB
0.4
l
0 0 0 . . . 1 2 3 llll llllllllllllllllllllll lllllllll l ll llllllllllllllll lll l l l llllllll ll lllllllllllllllllllllll l l l lllllllll l lllll l l l llllll l lllll l ll l l l ll ll l ll l l l l lll l lllllllll l l ll l llllll l llll l lllll l l l lll l l l lll ll l ll lllll l lllllllll l lll ll ll lll ll l l ll lllll ll ll ll llllll l llllll l lll l ll l l l lllll ll lllll l llllllll ll lllllllllllllllllllllllllll l l l llll l l l ll l l llllllllll ll ll l ll l ll l l l l l ll l llllll ll ll l lllllll l l l lllllllll l llllllll l lll l lll l lllll l lllll l llll l llllll llll ll l ll l ll ll ll ll lllll l lll l lllllllllllll lll llll l l llllllll l lll l l l llllll l lll l lllllllllllllllll l lllllll l l l l l l l l l l l l lllllll l lll l lllll ll l ll l l l ll l lll lll l ll l l lllll l lllllll lll llll l lll ll l ll llll l l l l l l l ll ll ll l lllllll l l l lll ll lll l l l lllll ll ll l ll l lll l l ll ll l lll l l l l llll l llllllll l l l lllllll l ll l lll l ll l l l lll l ll l l l llll l ll ll l llll l ll lll l l ll ll ll l l ll ll l l lll ll lllll l llllllll l lll l l l llll l llllllllll l ll l lllll l l l llllllllllllllllllll ll llllllllll l lllll llll lll l llll l l ll l l lll lll llllll ll l l ll ll lllllll ll l l lllllllllllll llll llll l l l ll l l l lll l l llllllll llll ll l ll ll l l ll ll ll l ll l l l l ll l l llllllllllll l llll l lllllll llll llllll lll ll ll l l l l ll lll lll ll l ll ll l l l llll l ll l l l ll l lll l l l l l ll l l l l l l l l l ll l l l lll l lllll l ll ll lll lllll l ll lllll l lll l lll l lllll l l l l l l ll llll l ll l lll lll l l l l l l lll ll llll lll llll l l l ll l lll l ll l l l ll ll ll l l llll l ll lll l ll ll l l l l l llll l lll l llll ll l l l l lll l lll ll lll l ll l l l l l ll l lllllll l lll l ll l l l lll ll lllll ll ll l llllllll lll ll llll lllll llll lll ll llll l lllll l lll l ll ll l ll llll lll l ll lllll l lll l llll l l ll llllllllllll l ll lllllllll l l ll llllll l l llll ll l lllllll llll l lll ll ll lll l ll ll lllll ll l lll ll l ll lll llll l lllll ll l lll lllllll l ll l lll lll ll l l l l llll ll lll l lllllll l llllll l ll l llllllll l llllll l llll ll l lll ll l l l llllll lll l lllll l l ll llll l ll lllllllllll l lll l lllllll ll l l ll llllll llll l llll l lll l llll lllll ll llll ll l lllllll l l llll llllll l ll llllll lllllll llllll l l l lllllllll llllllllll l lllll lllllllllllllllllll lll lllllll llllllllll llllllll lll l l l l llllll l l l l llllllll lll llllllll lllllll l llllllllllllllllllll llllllllllllllllllllllllllllll llllll llll llll llllllllllll llllllllllllllll lllll llll llllllllll l llllllll llllllllllllllllllllllllllll lllllllllllllllllllllllllllllllllllllllllllllllllllllllllll ll ll l llllllllllllllllllllllllllllllllllllll l lll lllllll llllllllllll lllllllllllllllll lllll lll llllllll lllllllllllll lllllllllllll lll lllllllll l l llllllllllllllllllll llllllllllllllllllllllllll l lllllllllllllllll lllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllll l llllllllllllllllllllllllll l lllllllllllllllllllllll lllllllllllllllll lllllllllllllllllllllllllllllllllllllllllllll lllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllll llllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllll
0.0
0.0 0.1 0.2 0.3 0.4
Shin probabilities
(a) Home win
seitilibaborp cisaB
1.00
0
0 0 0
.
. . .
0
2 5 7
0
5 0 5 llllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllll l lllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllll llllllllllllllllllllllllllllllllllllllllll llllllllllllllllllllll lllllllllllllllllllll lllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllll l llll l llllllllllllllllllllllllll lllllllllllllllllllllllllllllllllllllllllllll l llllllllllllllllllllllllllllllllllll llllllllllllllllll llllllllllllllllllllllllllll llllllllllllllllllllllllllllllllllllllllllllllllllll l lllllllllllllllllllllllllllll lllllllllllllll l l l lllllllllllll l llllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllll l lllllll llllllllllllllllllllll llllllllll l lllllllllllllllllllllllllllllllllll llllllllllllllllllllllllllllllllllllll llllllllllllllllllllllllllllllllllllll l lllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllll lllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllllll l llllllllllllllllllllllll l lll l lllllll lllllllllllllllllllllllllllllllllllll lllllllllllllllllllll l llllllllllllllllllllllllllllllll llllllllllllllllllllll l llll l ll l lll l ll l llllll l lll llll l llllllllllllll l l ll llllll l llllllllllll l ll lll l ll lll l llllll l ll l l lll ll l ll l l l l l ll ll llllll l l l l lll lllllll ll l ll l l ll l l l l l lll l lllllll l l lllllll l ll l ll l l l ll ll llll l lll l llllllll l lllllllllllllll l l l l l lllllllllll l l ll lll l llllllllll l llll l lll l lllll l lll llllll lll l lll l ll l ll llllllllllllll ll ll l l llllllllllllll lll llllllll l lllllll
lllllllll
0.00 0.25 0.50 0.75 1.00
Shin probabilities
(b) Draw
seitilibaborp cisaB
(c) Away win
Figure 1: Comparison between Shin probabilities (x-axis) and basic normalised
probabilities (y-axis) for the Spanish La Liga championship (seasons from 2007/2008
to 2016/2017), according to seven different bookmakers.
Both of these methods yield probabilities, with the difference that Shin’s procedure
entails a function of the insider traders’ rate which needs to be minimised for every
match. Figure 1 displays the three-way betting probabilities obtained through the
two procedures described above for La Liga (Spanish championship), from the sea-
son 2007-2008 to the season 2016-2017. As may be noted, the Draw probabilities
obtained with the basic normalisation tend to be higher than those obtained with
Shin’s procedure. Conversely, as a home win and an away win tend to become more
likely, Shin’s procedure tends to favour them.
As is intuitive, a higher probability of a home win should somehow be associated with
a greater number of goals scored by the home team, and the same for an away team.

| 10 Egidi et | al. |     |     |     |     |
| ----------- | --- | --- | --- | --- | --- |
3 Model
| 3.1 Model | for the | scores |     |     |     |
| --------- | ------- | ------ | --- | --- | --- |
Here, y = (y ,y ) denotes the vector of observed scores, where y and y are
|     | m1 m2 |     |     | m1  | m2  |
| --- | ----- | --- | --- | --- | --- |
the number of goals scored by the home team and by the away team respectively in
the m-th match of the dataset. According to the motivations provided by Baio and
Blangiardo (2010), in this paper we adopt a conditional independence assumption
between the scores. This choice allows for a simpler formulation for the likelihood
function and, later on, for the direct inclusion of the bookmakers’ odds into the model
through the Skellam distribution (Karlis and Ntzoufras, 2009). The model for the
| scores is then | specified as: |      |             |     |       |
| -------------- | ------------- | ---- | ----------- | --- | ----- |
|                |               | y |θ | ∼ Poisson(θ | )   |       |
|                |               | m1   | m1          | m1  |       |
|                |               | y |θ | ∼ Poisson(θ | ),  | (3.1) |
|                |               | m2   | m2          | m2  |       |
|                |               | y    | ⊥y |θ ,θ    | ,   |       |
|                |               | m1   | m2 m1 m2    |     |       |
where y is modelled as conditionally independent Poisson and the joint parameter
θ = (θ ,θ ) represents the scoring intensities in the m-th game, for the home
| m1 m2 |     |     |     |     |     |
| ----- | --- | --- | --- | --- | --- |
team and for the away team respectively. In what follows, we will refer to (3.1)
as the basic model, which is estimated using the past scores. The main novelty of
this paper consists of enriching this specification by including the extra information
which stems from the bookmakers’ betting odds. Thus, for each pair of match m and
πs
bookmaker s, s = 1,...,S the betting probabilities , i ∈ ∆ , derived with one of
i,m m
ˆs ˆs ˆs
the methods in Section 2, may be used to find out the values θ = (θ ,θ ), which
m1 m2
| solve the following | nonlinear | system | of equations: |     |     |
| ------------------- | --------- | ------ | ------------- | --- | --- |

|     |     |     |       |        |      |     |     | Modelling |     | football scores | 11  |
| --- | --- | --- | ----- | ------ | ---- | --- | --- | --------- | --- | --------------- | --- |
|     |     |     | πs    | +πs    | =P(y |     | ≥ y | |θs       | ,θs | )               |     |
|     |     |     |       |        |      | m1  | m2  |           |     |                 |     |
|     |     |     | Win,m | Draw,m |      |     |     | m1        | m2  |                 |     |
(3.2)
|     |     |     |     | πs     | =P(y |     | < y | |θs | ,θs | ).  |     |
| --- | --- | --- | --- | ------ | ---- | --- | --- | --- | --- | --- | --- |
|     |     |     |     | Loss,m |      | m1  | m2  | m1  | m2  |     |     |
The existence of these values is guaranteed by the fact that, under (3.1), y −y ∼
m1 m2
PD(θ ,θ ), where PD denotes the Poisson-Difference distribution, also known as
| m1  | m2  |     |     |     |     |     |     |     |     |     |     |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
Skellam distribution, with parameters θ ,θ and mean θ −θ . In such a way, we
|     |     |     |     |     | m1  | m2  |     |     | m1  | m2  |     |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
ˆs ˆs
obtain for each pair (m,s) the implicit scoring rates θ ,θ , somehow inferring the
|     |     |     |     |     |     |     |     | m1  | m2  |     |     |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
scoring intensities implicit in the three-way bookmakers’ odds. Now, we consider our
|     |     |     |     |     |     |     |     |     |     | ˆs ˆs |     |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | ----- | --- |
augmented dataset by including as auxiliary data the observed θ ,θ . For every
|            |      |        |                |      |       |       |     |             |     | m1 m2 |     |
| ---------- | ---- | ------ | -------------- | ---- | ----- | ----- | --- | ----------- | --- | ----- | --- |
| m, our new | data | vector | is represented |      | by:   |       |     |             |     |       |     |
|            |      |        | (y,θˆs)        |      |       | ˆs ˆs |     |             |     |       |     |
|            |      |        |                | = (y | ,y ,θ | ,θ    | , s | = 1,...,S). |     |       |     |
|            |      |        |                | m1   | m2    | m1    | m2  |             |     |       |     |
Now, from Equation (3.1) we move to the following specification:
|     |     | y   | |θ ,λ | ∼ Poisson(p |     | θ   | +(1−p |     | )λ  | )   |     |
| --- | --- | --- | ----- | ----------- | --- | --- | ----- | --- | --- | --- | --- |
|     |     | m1  | m1    | m1          |     | m1  | m1    |     | m1  | m1  |     |
(3.3)
|     |     | y   | |θ ,λ | ∼ Poisson(p |     | θ   | +(1−p |     | )λ  | ),  |     |
| --- | --- | --- | ----- | ----------- | --- | --- | ----- | --- | --- | --- | --- |
|     |     | m2  | m2    | m2          |     | m2  | m2    |     | m2  | m2  |     |
where λ , λ are bookmakers’ parameters introduced for modelling the additional
m1 m2
data θ ˆs ,θ ˆs , s = 1,...,S, as explained in the next section. Parameters p ,p are
m1 m2
| m1  | m2  |     |     |     |     |     |     |     |     |     |     |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
assigned a non-informative prior distribution, with hyper-parameters a and b, e.g.
p ∼ Beta(a,b).
m·
| 3.2 Model |     | for | the rates |     |     |     |     |     |     |     |     |
| --------- | --- | --- | --------- | --- | --- | --- | --- | --- | --- | --- | --- |
Equation (3.3) introduced a convex combination for the Poisson parameters, account-
ing for both the scoring rates θ ,θ and the bookmakers’ parameters λ ,λ . Denot-
|     |     |     |     | ·1 ·2 |     |     |     |     |     | ·1 ·2 |     |
| --- | --- | --- | --- | ----- | --- | --- | --- | --- | --- | ----- | --- |

| 12  | Egidi et al. |     |     |     |     |
| --- | ------------ | --- | --- | --- | --- |
ing with T the number of teams, the common specification for the scoring intensities
| is a log-linear | model in | which for | each t, | t = 1,...,T: |       |
| --------------- | -------- | --------- | ------- | ------------ | ----- |
|                 |          | log(θ )   | = µ+att |              | +def  |
|                 |          | m1        |         | t[m]1        | t[m]2 |
(3.4)
|     |     | log(θ ) | = att | +def |       |
| --- | --- | ------- | ----- | ---- | ----- |
|     |     | m2      | t[m]2 |      | t[m]1 |
with the nested index t[m] denoting the team t in the m-th game. The parameter µ
represents the well-known football advantage of playing at home, and is assumed to
be constant for all the teams over time, as in the current literature. The attack and
defence strengths of the competing teams are modelled by the parameters att and
def respectively. Baio and Blangiardo (2010) and Dixon and Coles (1997) assume
that these team-specific effects do not vary over the time, and this represents a major
limitation in their models. In fact, Dixon and Robinson (1998) show that the attack
and defence effects are not static and and may even vary during a single match; thus,
a static assumption is often not reliable for making predictions and represents a crude
approximation of the reality. Rue and Salvesen (2000) propose a generalised linear
Bayesian model in which the team-effects at match time τ are drawn from a Normal
distribution centred at the team-effects at match time τ − 1, and with a variance
term depending on the time difference. We make a seasonal assumption considering
the effects for the season τ following a Normal distribution centred at the previous
seasonal effect plus a fixed component. For each t = 1,...,T, τ = 2,...,T :
,σ2
|     |     | att ∼ | N(µ | +att  | )   |
| --- | --- | ----- | --- | ----- | --- |
|     |     | t,τ   | att | t,τ−1 | att |
(3.5)
|     |     | def ∼ | N(µ | +def  | ,σ2 ), |
| --- | --- | ----- | --- | ----- | ------ |
|     |     | t,τ   | def | t,τ−1 |        |
def
| while, | for the first season, | we assume: |     |     |     |
| ------ | --------------------- | ---------- | --- | --- | --- |

|     |     |     |           | Modelling | football | scores | 13  |
| --- | --- | --- | --------- | --------- | -------- | ------ | --- |
|     |     |     | att ∼ N(µ | ,σ2 )     |          |        |     |
|     |     |     | t,1       | att att   |          |        |     |
(3.6)
,σ2
|     |     |     | def ∼ N(µ | ).      |     |     |     |
| --- | --- | --- | --------- | ------- | --- | --- | --- |
|     |     |     | t,1       | def def |     |     |     |
As outlined in the literature, we need to impose a ‘zero-sum’ identifiability constraint
| within each | season   | to these random | effects: |                 |            |     |     |
| ----------- | -------- | --------------- | -------- | --------------- | ---------- | --- | --- |
|             | T        |                 | T        |                 |            |     |     |
|             | (cid:88) |                 | (cid:88) |                 |            |     |     |
|             | att      | = 0,            | def =    | 0, t = 1,...,T, | τ = 1,...T | ,   |     |
|             |          | t,τ             | t,τ      |                 |            |     |     |
|             | t=1      |                 | t=1      |                 |            |     |     |
whereas µ and the hyperparameters of our model are assigned weakly informative
priors:
|     |     | µ,µ | ,µ ∼N(0,10) |     |     |     |     |
| --- | --- | --- | ----------- | --- | --- | --- | --- |
att def
σ ,σ ∼Cauchy+(0,2.5),
att def
where Cauchy+ denotes the half-Cauchy distribution, centred in 0 and with scale 2.5.1
The team-specific effects modelled through Equations (3.5) and (3.6) are estimated
from the past scores in the dataset. As expressed in (3.3), we add a level to the
hierarchy, by including the implicit scoring rates as a separate data model. Given,
then, a further level which consists of S bookmakers, it is natural to consider λ ,λ
|     |     |     |     |     |     | m1  | m2  |
| --- | --- | --- | --- | --- | --- | --- | --- |
as the model parameters for the observed θ ˆs ,θ ˆs . More precisely, these parameters
m1 m2
represent the means of two truncated Normal distributions for the further implicit
| scoring rates | model: |          |            |          |     |     |     |
| ------------- | ------ | -------- | ---------- | -------- | --- | --- | --- |
|               |        | ˆ1       | ˆS         |          |     |     |     |
|               |        | θ ,...,θ | ∼ truncN(λ | ,τ2,0,∞) |     |     |     |
|               |        | m1       | m1         | m1 1     |     |     |     |
(3.7)
|     |     | ˆ1       | ˆS         |           |     |     |     |
| --- | --- | -------- | ---------- | --------- | --- | --- | --- |
|     |     | θ ,...,θ | ∼ truncN(λ | ,τ2,0,∞), |     |     |     |
|     |     | m2       | m2         | m2 2      |     |     |     |
1On the choice of the half-Cauchy distribution for scale parameters, see Gelman et al. (2006).

| 14 Egidi | et al. |     |     |     |     |     |
| -------- | ------ | --- | --- | --- | --- | --- |
wheretruncN(µ,σ2,a,b)isthecommonnotationforthedensityofatruncatedNormal
with parameters µ ∈ R,σ2 ∈ R+ and defined in the interval [a,b]. λ ,λ are in
m1 m2
| turn assigned | two truncated | Normal | distributions: |          |     |     |
| ------------- | ------------- | ------ | -------------- | -------- | --- | --- |
|               |               | λ ∼    | truncN(α       | ,10,0,∞) |     |     |
|               |               | m1     |                | 1        |     |     |
(3.8)
|                      |     | λ ∼    | truncN(α | ,10,0,∞), |     |     |
| -------------------- | --- | ------ | -------- | --------- | --- | --- |
|                      |     | m2     |          | 2         |     |     |
| with hyperparameters |     | α ,α . |          |           |     |     |
1 2
| 4 Applications |     | and results: |     | top four | European | leagues |
| -------------- | --- | ------------ | --- | -------- | -------- | ------- |
4.1 Data
We collected the exact scores for the top four European professional leagues—Italian
Serie A, English Premier League, German Bundesliga, and Spanish La Liga—from
season2007/2008to2016/2017. Moreover, wealsocollectedallthethree-wayoddsfor
the following bookmakers: Bet365, Bet&Win, Interwetten, Ladbrokes, Sportingbet,
VC Bet, William Hill. All these data have been downloaded from the public available
page http://www.football-data.co.uk/. We are interested in both (a) posterior
predictive checks in terms of replicated data under our models, and (b) out-of-sample
predictions for a new dataset. According to point (b), which appears to be more
appealing for fans, bettors and statisticians, let T denote the training set, and T the
|     |     |     |     | r   |     | s   |
| --- | --- | --- | --- | --- | --- | --- |
test set. Our training set contains the results of nine seasons for each professional
| league, and | our test | set contains the | results | of the tenth | season. |     |
| ----------- | -------- | ---------------- | ------- | ------------ | ------- | --- |
ThemodelcodinghasbeenimplementedinWinBUGS(Spiegelhalteretal.,2003)andin
Stan (Stan Development Team, 2016). We ran our MCMC simulation for H = 5000
iterations, with a burn-in period of 1000, and we monitored the convergence using

Modelling football scores 15
the usual MCMC diagnostic (Gelman et al., 2014).
4.2 Parameter estimates
As broadly explained in Section 3, the model in (3.3) combines historical information
about the scores and betting information about the odds. We acknowledge that the
scoring rate is a convex combination that borrows strengths from both the sources
of information. Figure 2 displays the posterior estimates for the attack and the de-
fence parameters associated with the teams belonging to the English Premier League
during the test set season 2016-2017. The larger is the team- attack parameter, and
the greater is the attacking quality for that team; conversely, the lower is the team-
defence parameter, and the better is the defence power for that team. As a general
comment, after reminding the reader that these quantities are estimated using only
the historical results, the pattern seems to reflect the actual strength of the teams
across the seasons. For example Chelsea and Manchester City register the highest
effects for the attack and the lowest for the defence across the nine seasons consid-
ered: consequently, the out-of-sample estimates for the tenth season mirror previous
performance. Conversely, weaker teams are associated with an inverse pattern: see
for instance Hull City, Middlesbrough, and Sunderland, all relegated at the end of
the season. It is worth noting that some wide posterior bars are associated to those
teams with fewer seasonal observations: in fact, for simplicity, we do not account
for a relegation system, and some teams have been observed less during the seasons
considered.
Figure 3 displays the ordered 50% confidence bars for the marginal posteriors of the
probabilities parameter p ,p ,m = 1,...,M, which appear in (3.3), computed
m1 m2
for the German Bundesliga. Despite the high variability, these plots suggest that

| 16  | Egidi | et al. |     |     |     |     |     |     |     |
| --- | ----- | ------ | --- | --- | --- | --- | --- | --- | --- |
belonging Figure
2:
Teams' effects
to
Posterior
| the     |     | −0.4    |     | −0.4    |     | −0.4    |     | −0.4    |     |
| ------- | --- | ------- | --- | ------- | --- | ------- | --- | ------- | --- |
|         |     | 0.0 0.4 | 0.8 | 0.0 0.4 | 0.8 | 0.0 0.4 | 0.8 | 0.0 0.4 | 0.8 |
| Premier |     | 07/08   |     | 07/08   |     | 07/08   |     | 07/08   |     |
for teams of Premier League 2016/2017 Attack and defense effects (50% posterior bars)
| 50% |     |       |         |       | Man United |       |         |       |         |
| --- | --- | ----- | ------- | ----- | ---------- | ----- | ------- | ----- | ------- |
|     |     |       | Swansea |       |            |       | Everton |       | Arsenal |
|     |     | 11/12 |         | 11/12 |            | 11/12 |         | 11/12 |         |
League confidence
|            |     | 16/17   |     | 16/17   |     | 16/17   |     | 16/17   |     |
| ---------- | --- | ------- | --- | ------- | --- | ------- | --- | ------- | --- |
| 2016/2017. |     | −0.4    |     | −0.4    |     | −0.4    |     | −0.4    |     |
|            |     | 0.0 0.4 | 0.8 | 0.0 0.4 | 0.8 | 0.0 0.4 | 0.8 | 0.0 0.4 | 0.8 |
bars
|     |     | 07/08 |     | 07/08 |     | 07/08 |     | 07/08 |     |
| --- | --- | ----- | --- | ----- | --- | ----- | --- | ----- | --- |
Middlesbrough
| for |     |     |     |     |     |     |     |     | Bournemouth |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | ----------- |
Tottenham
|     |     | 11/12 |     | 11/12 |     | 11/12 |     | 11/12 |     |
| --- | --- | ----- | --- | ----- | --- | ----- | --- | ----- | --- |
Hull
Wider the
attack
|     |     | 16/17 |     | 16/17 |     | 16/17 |     | 16/17 |     |
| --- | --- | ----- | --- | ----- | --- | ----- | --- | ----- | --- |
posterior
|          |         | −0.4    |         | −0.4    |             | −0.4    |           | −0.4    |         |
| -------- | ------- | ------- | ------- | ------- | ----------- | ------- | --------- | ------- | ------- |
| (red)    |         | 0.0 0.4 | 0.8     | 0.0 0.4 | 0.8         | 0.0 0.4 | 0.8       | 0.0 0.4 | 0.8     |
|          |         | 07/08   |         | 07/08   |             | 07/08   |           | 07/08   |         |
| bars and | Seasons |         |         |         | Southampton |         |           |         |         |
|          |         |         | Watford |         |             |         | Leicester |         | Burnley |
|          |         | 11/12   |         | 11/12   |             | 11/12   |           | 11/12   |         |
the
are
defence
associated
|     |     | 16/17   |     | 16/17   |     | 16/17   |     | 16/17   |     |
| --- | --- | ------- | --- | ------- | --- | ------- | --- | ------- | --- |
|     |     | −0.4    |     | −0.4    |     | −0.4    |     | −0.4    |     |
|     |     | 0.0 0.4 | 0.8 | 0.0 0.4 | 0.8 | 0.0 0.4 | 0.8 | 0.0 0.4 | 0.8 |
(blue)
|     |     | 07/08 |     | 07/08 |     | 07/08 |     | 07/08 |     |
| --- | --- | ----- | --- | ----- | --- | ----- | --- | ----- | --- |
with
West Brom
Liverpool
| effects |     | 11/12 |     | 11/12 |       | 11/12 |     | 11/12 | Chelsea |
| ------- | --- | ----- | --- | ----- | ----- | ----- | --- | ----- | ------- |
| teams   |     |       |     |       | Stoke |       |     |       |         |
| along   |     | 16/17 |     | 16/17 |       | 16/17 |     | 16/17 |         |
reporting
|     |     | −0.4    |     | −0.4    |     | −0.4    |     | −0.4    |     |
| --- | --- | ------- | --- | ------- | --- | ------- | --- | ------- | --- |
| the |     | 0.0 0.4 | 0.8 | 0.0 0.4 | 0.8 | 0.0 0.4 | 0.8 | 0.0 0.4 | 0.8 |
|     |     | 07/08   |     | 07/08   |     | 07/08   |     | 07/08   |     |
10
fewer
Crystal Palace
| seasons |     |     | West Ham |     | Sunderland |     |     |     |     |
| ------- | --- | --- | -------- | --- | ---------- | --- | --- | --- | --- |
Man City
|     |     | 11/12 |     | 11/12 |     | 11/12 |     | 11/12 |     |
| --- | --- | ----- | --- | ----- | --- | ----- | --- | ----- | --- |
observations.
for
|     |     | 16/17 |     | 16/17 |     | 16/17 |     | 16/17 |     |
| --- | --- | ----- | --- | ----- | --- | ----- | --- | ----- | --- |
the
teams

|     |      |     |     |      | Modelling | football scores | 17  |
| --- | ---- | --- | --- | ---- | --------- | --------------- | --- |
|     | 0.75 |     |     | 0.75 |           |                 |     |
| 1p  |      |     |     | 2p   |           |                 |     |
|     | 0.50 |     |     | 0.50 |           |                 |     |
0.25
0.25
|     | 0   | 1000  | 2000 | 0   | 1000 | 2000  |     |
| --- | --- | ----- | ---- | --- | ---- | ----- | --- |
|     |     | Games |      |     |      | Games |     |
|     |     | (a)   | p    |     | (b)  | p     |     |
|     |     |       | ·1   |     |      | ·2    |     |
Figure 3: Ordered posterior 50% confidence bars for parameters p , p for German
·1 ·2
| Bundesliga | (from | 2007-2008 | to 2015-2016), | 2754 matches. |     |     |     |
| ---------- | ----- | --------- | -------------- | ------------- | --- | --- | --- |
the amount of information that stems from the bookmakers is comparable with that
arising from historical information. Then, the convex combination in (3.3) seems to
| be an | adequate | option | for our purposes. |     |     |     |     |
| ----- | -------- | ------ | ----------------- | --- | --- | --- | --- |
| 4.3   | Model    | fit    |                   |     |     |     |     |
As broadly explained in Gelman et al. (2014), once we obtain some estimates from
a Bayesian model we should assess the fit of this model to the data at hand and the
plausibility of such model, given the purposes for which it was built. The principal
tool designed for achieving this task is posterior predictive checking. This post-model
procedure consists of verifying whether some additional replicated data under our
model are similar to the observed data. Thus, we draw simulated values yrep from
| the joint | predictive | distribution | of replicated   | data:                |     |     |     |
| --------- | ---------- | ------------ | --------------- | -------------------- | --- | --- | --- |
|           |            |              | (cid:90)        | (cid:90)             |     |     |     |
|           |            | p(yrep|y)    | = p(yrep,θ|y)dθ | = p(θ|y)p(yrep|θ)dθ. |     |     |     |
|           |            |              | Θ               | Θ                    |     |     |     |

18 Egidi et al.
It is worth noting that the symbol yrep used here is different from the symbol y˜ used
in the next section. The former is just a replication of y, the latter is any future
observable value.
Then, we define a test statistic T(y) for assessing the discrepancy between the model
and the data. A lack of fit of the model with respect to the posterior predictive
distributionmaybemeasuredbytail-areaposteriorprobabilities,orBayesianp-values
p = P(T(yrep) > T(y)|y). (4.1)
B
As a practical utility, we usually do not compute the integral in (4.3), but compute
the posterior predictive distribution through simulation. If we denote with θ(s), s =
1,...,S the s-th MCMC draw from the posterior distribution of θ, we just draw yrep
from the predictive distribution p(yrep|θ(s)). Hence, an estimate for the Bayesian p-
value is given by the proportion of the S simulations for which the quantity T(yrep (s))
exceeds the observed quantity T(y). From an interpretative point of view, an extreme
p-value—too close to 0 or 1—suggests a lack of fit of the model compared to the
observed data.
Rather than comparing the posterior distribution of some statistics with their ob-
served values (Gelman et al., 2014), we propose a slightly different approach, allowing
for a broader comparison of the replicated data under the model. Figure 4 displays
the replicated distributions yrep−yrep (grey areas) and the observed goals’ difference
1 2
(red horizontal line) from the top four European leagues. From this plots the fit
of the model seems good: in other words, the replicated data under the model are
plausible and close to the data at hand. As it may be noted, the variability of the
replicated goals’ difference amounting to -1, 0, 1 is greater than the variability for
a goals’ difference of -3 or 3. Moreover, the observed goals’ differences always fall

|     |     |     |     | Modelling | football scores | 19  |
| --- | --- | --- | --- | --------- | --------------- | --- |
within the replicated distributions. In correspondence of a draw—goal difference of
0—the observed goals’ differences register an high posterior probability if compared
| with the | corresponding  | replicated | distribution. |     |         |     |
| -------- | -------------- | ---------- | ------------- | --- | ------- | --- |
|          | (a) Bundesliga |            |               | (b) | La Liga |     |
|          | (c) Premier    | League     |               | (d) | Serie A |     |
Figure 4: PP check for the goals’ difference y − y against the replicated goals’
1 2
differenceyrep−yrep
|     |     | forthetopfourEuropeanleagues. |     | Foreachleague, | thegraphical |     |
| --- | --- | ----------------------------- | --- | -------------- | ------------ | --- |
1 2
posterior predictive checks show that the model fits the data well.
| 4.4 Prediction |     | and posterior | probabilities |     |     |     |
| -------------- | --- | ------------- | ------------- | --- | --- | --- |
The main appeal of a statistical model relies on its predictive accuracy. As usual in
a Bayesian framework, the prediction for a new dataset may be performed directly
via the posterior predictive distribution for our unknown set of observable values.

| 20 Egidi | et al. |     |     |
| -------- | ------ | --- | --- |
Following the same notation of Gelman et al. (2014), let us denote with y˜ a generic
unknown observable. Its distribution is then conditional on the observed y,
|     |         | (cid:90)      | (cid:90)           |
| --- | ------- | ------------- | ------------------ |
|     | p(y˜|y) | = p(y˜,θ|y)dθ | = p(θ|y)p(y˜|θ)dθ, |
|     |         | Θ             | Θ                  |
where the conditional independence of y and y˜ given θ is assumed. Figure 5 displays
the posterior predictive distributions for Real Madrid-Barcelona, Spanish La Liga
2016/2017, and for Sampdoria-Juventus, Italian Serie A. The red square indicates the
observed result, (2,3) for the first match and (0,1) for the second match respectively.
Darker regions are associated with higher posterior probabilities. According to the
model, the most likely result for the first game is (2,1), with an associated posterior
probability slightly greater than 0.08, whereas the most likely result coincide with the
| actual result | (0,1) for the | second game. |     |
| ------------- | ------------- | ------------ | --- |
These plots are not actually suggesting the most likely result: would it be smart to
betonaneventwithanassociatedprobabilityabout0.09? Maybe, not. Rather, these
plots provide a picture that acknowledges the large uncertainty of the prediction. We
are not really interested in a model that often indicates a rare result that has been
observed as the most likely outcome; we suspect, in fact, that a model which would
favour the outcome (2,3) as most (or quite) likely, is probably not a good model.
Rather, being aware of the unpredictable nature of football, we would like to grasp
the posterior uncertainty of a match outcome in such a way that the actual result is
| not extreme | in the predictive | distribution. |     |
| ----------- | ----------------- | ------------- | --- |
Table 1 and Table 2 report the estimated posterior probabilities for each team being
the first, the second, and the third; the first relegated, the second relegated, and the
third relegated for each of the top four leagues, together with the observed rank and
the achieved points, respectively. At the beginning of the 2016-2017 season, Bayern

|      |                         |     |      |                      | Modelling | football scores | 21    |
| ---- | ----------------------- | --- | ---- | -------------------- | --------- | --------------- | ----- |
|      | Real Madrid − Barcelona |     |      | Sampdoria − Juventus |           |                 |       |
| 4    |                         |     |      | 4                    |           |                 |       |
|      |                         |     | Prob |                      |           |                 | Prob  |
|      |                         |     | 0.08 |                      |           |                 | 0.125 |
| yawA |                         |     | 0.06 | yawA                 |           |                 | 0.100 |
0.075
0.04
| 2   |      |     |      | 2   |      |     | 0.050 |
| --- | ---- | --- | ---- | --- | ---- | --- | ----- |
|     |      |     | 0.02 |     |      |     | 0.025 |
| 0   |      |     |      | 0   |      |     |       |
|     | 0 2  | 4   |      | 0   | 2    | 4   |       |
|     | Home |     |      |     | Home |     |       |
Figure 5: Posterior predictive distribution of the possible results for the match
RealMadrid-Barcelona, SpanishLaLiga2016/2017, andSampdoria-Juventus, Italian
SerieA2016-2017. Boththeplotsreporttheposterioruncertaintyrelatedtotheexact
predicted outcome. Darker regions are associated with higher posterior probabilities
| and red | square corresponds | with the | observed | result. |     |     |     |
| ------- | ------------------ | -------- | -------- | ------- | --- | --- | --- |
Munich had an estimated probability 0.8168 of winning the German league, which
it actually did; in Italy, Juventus had an high probability of being the first (0.592)
as well. Conversely, Chelsea had a low associated probability to win the English
Premier League at the beginning of the season, and this is mainly due to the bad
results obtained by Chelsea in the previous season. Of course, the model does not
account for the players’/managers’ transfer market occurring in the summer period.
In July 2016, Chelsea hired Antonio Conte, one of the best European managers, who
won the English Premier League on his first attempt. For the relegated teams, it is
worth noting that Pescara has high estimated probability to be the worst team of the
Italian league (0.46). Globally, the model appears able to identify the teams with an
| associated | high relegation’s | posterior | probability. |     |     |     |     |
| ---------- | ----------------- | --------- | ------------ | --- | --- | --- | --- |
Figure 6 provides posterior 50% confidence bars (grey ribbons) for the predicted
achieved points for each team in top four European leagues 2016-2017 at the end of

22 Egidi et al.
Table 1: Estimated posterior probabilities for each team being the first, the second,
and the third in the Bundesliga, Premier League, La Liga and Serie A 2016-2017,
together with the observed rank and the number of points achieved.
|     | Team          | P(1st) | P(2nd) | P(3rd) Actual | rank | Points |
| --- | ------------- | ------ | ------ | ------------- | ---- | ------ |
|     | Bayern Munich | 0.8168 | 0.1508 | 0.0248        | 1    | 82     |
|     | RB Leipzig    | 0.008  | 0.0284 | 0.0608        | 2    | 67     |
|     | Dortmund      | 0.1332 | 0.4712 | 0.1856        | 3    | 64     |
|     | Chelsea       | 0.1396 | 0.1592 | 0.1584        | 1    | 93     |
|     | Tottenham     | 0.1096 | 0.132  | 0.1424        | 2    | 86     |
|     | Man City      | 0.3904 | 0.2004 | 0.1388        | 3    | 78     |
|     | Real Madrid   | 0.3868 | 0.4844 | 0.1076        | 1    | 93     |
|     | Barcelona     | 0.5652 | 0.3536 | 0.0728        | 2    | 90     |
|     | Ath Madrid    | 0.046  | 0.1348 | 0.5556        | 3    | 78     |
|     | Juventus      | 0.592  | 0.2335 | 0.107         | 1    | 91     |
|     | Roma          | 0.1535 | 0.263  | 0.2595        | 2    | 87     |
|     | Napoli        | 0.206  | 0.2965 | 0.213         | 3    | 86     |
Table 2: Estimated posterior probabilities for each team being the first, the second,
and the third relegated team in the Bundesliga, Premier League, La Liga, and Serie
A 2016-2017, together with the observed rank and the number of points achieved.
|               | Team       | P(1st rel) | P(2nd  | rel) P(3d rel) | Actual | rank Points |
| ------------- | ---------- | ---------- | ------ | -------------- | ------ | ----------- |
|               | Wolfsburg  | 0.0212     | 0.0236 | 0.0064         | 16     | 37          |
|               | Ingolstadt | 0.0952     | 0.0904 | 0.0912         | 17     | 32          |
| Darmstadt     |            | 0.1192     | 0.1552 | 0.2528         | 18     | 25          |
|               | Hull       | 0.1384     | 0.1512 | 0.1428         | 18     | 34          |
| Middlesbrough |            | 0.118      | 0.1448 | 0.1812         | 19     | 28          |
| Sunderland    |            | 0.1272     | 0.1228 | 0.1144         | 20     | 24          |
|               | Sp Gijon   | 0.1132     | 0.1112 | 0.1016         | 18     | 31          |
|               | Osasuna    | 0.1464     | 0.174  | 0.228          | 19     | 22          |
|               | Granada    | 0.138      | 0.1748 | 0.2476         | 20     | 20          |
|               | Empoli     | 0.0795     | 0.066  | 0.0415         | 18     | 32          |
|               | Palermo    | 0.132      | 0.1765 | 0.1205         | 19     | 26          |
|               | Pescara    | 0.1215     | 0.178  | 0.46           | 20     | 18          |

|     |     |     |     |     |     |     |     | Modelling |     | football |     | scores | 23  |
| --- | --- | --- | --- | --- | --- | --- | --- | --------- | --- | -------- | --- | ------ | --- |
|     | l   |     |     |     |     |     |     | l         |     |          |     |        |     |
| 80  |     |     |     |     |     |     |     | l         |     |          |     |        |     |
80
|     |     |     |     |     |     |     | l l | l   |     |     |     |     |     |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
l
|     | l   |     |     | l   |     |     |     |     | l   |     |     |     |     |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
stnioP 60
|     |     |     |     |     |     |     | stnioP 60 |     |     | l   |     |     |     |
| --- | --- | --- | --- | --- | --- | --- | --------- | --- | --- | --- | --- | --- | --- |
|     |     |     | l   | l   | l   |     |           |     |     |     |     |     |     |
|     |     | l   |     |     |     | l   |           |     |     |     |     |     |     |
|     |     | l   |     |     | l   |     |           |     | l   | l   |     | l l |     |
| 40  |     | l   |     |     | l   | l   |           |     | l   | l   | l l |     |     |
|     |     | l   | l   |     |     |     | 40        |     |     |     | l   |     | l   |
|     |     |     |     |     |     | l   |           |     |     |     |     |     | l   |
|     |     |     |     |     |     |     | l         |     |     |     |     |     | l   |
l
|     | hcinuM nreyaB dnumtroD | hcabdalg'M nesukreveL 40 eklahcS grubsfloW | gizpieL BR zniaM nloK CF | miehneffoH grubierF | grubsguA trufknarF niE ahtreH | tdatslognI nemerB redreW grubmaH | tdatsmraD        |                             |                                  |                                 |                       |                                  |                            |
| --- | ---------------------- | ------------------------------------------ | ------------------------ | ------------------- | ----------------------------- | -------------------------------- | ---------------- | --------------------------- | -------------------------------- | ------------------------------- | --------------------- | -------------------------------- | -------------------------- |
|     |                        |                                            |                          |                     |                               |                                  | ytiC naM lanesrA | aeslehC mahnettoT loopreviL | detinU naM notpmahtuoS retsecieL | notrevE maH tseW ecalaP latsyrC | ekotS aesnawS droftaW | morB tseW htuomenruoB dnalrednuS | lluH hguorbselddiM yelnruB |
|     |                        |                                            | Teams                    |                     |                               |                                  |                  |                             |                                  | Teams                           |                       |                                  |                            |
|     |                        | (a)                                        | Bundesliga               |                     |                               |                                  |                  | (b)                         | Premier                          | League                          |                       |                                  |                            |
l
|     | l l |     |     |     |     |     | l   | l   |     |     |     |     |     |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
80
80 l
|     |     |     |     |     |     |     |     | l   |     | l   |     |     |     |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
l
|        |     | l   |     |     |     |     |           |     | l   |     |     |     |     |
| ------ | --- | --- | --- | --- | --- | --- | --------- | --- | --- | --- | --- | --- | --- |
| stnioP |     | l   | l   |     |     |     | stnioP 60 | l   | l   |     |     |     |     |
60
|     |     |     |     | l   | l l |     |     |     | l   |     |     |     |     |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
l
|     |     |     | l l |     |     |     |     |     |     | l   | l   | l   |     |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
|     |     |     |     | l   |     |     | 40  |     |     |     | l   | l   |     |
| 40  |     |     | l   |     |     | l   |     |     |     |     |     |     |     |
|     |     |     |     |     | l   | l   |     |     |     | l   |     |     | l   |
|     |     |     |     |     |     | l   |     |     |     |     |     | l   |     |
l
l
| 20  |     |     |     |     |     | l   | 20  |     |     |     |     |     | l   |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
anolecraB dirdaM laeR dirdaM htA alliveS oabliB htA laerralliV aicnelaV dadeicoS samlaP saL agalaM atleC rabiE sevalA lonapsE senageL anuroC aL siteB nojiG pS adanarG anusasO sutnevuJ ilopaN amoR anitneroiF oizaL retnI naliM oniroT aoneG atnalatA oloussaS airodpmaS oveihC esenidU ilopmE angoloB irailgaC enotorC omrelaP aracseP
|     |     |     | Teams  |      |     |     |     |     |     | Teams   |     |     |     |
| --- | --- | --- | ------ | ---- | --- | --- | --- | --- | --- | ------- | --- | --- | --- |
|     |     |     | (c) La | Liga |     |     |     |     | (d) | Serie A |     |     |     |
Figure 6: Posterior 50% confidence bars (grey ribbons) for the achieved final points
of the top-four European leagues 2016-2017. Black dots are the observed points.
Black lines are the posterior medians. At a first glance, the pattern of the predicted
ranks appears to match the pattern of the observed ones, and the model calibration
| appears |     | satisfying. |     |     |     |     |     |     |     |     |     |     |     |
| ------- | --- | ----------- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |

24 Egidi et al.
their respective seasons, together with the observed final ranks. At a first glance, the
four predicted posterior ranks appear to detect a pattern similar to the observed ones,
with only a few exceptions. As may be noticed for Bundesliga (Panel (a)), Bayern
Munich’s prediction mirrors its actual strength in the 2016-2017 season, whereas
RB Leipzig was definitely underestimated by the model. Still, the model cannot
handle the budget’s information, and RB Leipzig was one of the richest teams in the
Bundesliga in 2016-2017. In the English Premier League (Panel (b)), Chelsea was
definitely underestimated by the model, whereas Manchester City actually gained
the predicted number of points (78). The predicted pattern for the Spanish La Liga
(Panel (c)) is extremely close to the one we observed, apart from the winner (our
model favoured Barcelona, second in the observed rank). The worst teams (Sporting
Gijon, Osasuna and Granada) are correctly predicted to be relegated. Also, for the
Italian Serie A, the predicted ranks globally match the observed ranks. The outlier
is represented by Atalanta, a team that performed incredibly well and qualified for
the Europa League at the end of the last season. As a general comment, we may
conclude that these plots show a good model calibration, since more or less half of
the observed points fall in the posterior 50% confidence bars.
5 A preliminary betting strategy
In this section we provide a real betting experiment, assessing the performance of
our model compared to the existing betting odds. In a betting strategy, two main
questions arise: it is worth betting on a given single match? If so, how much is
worth betting? In Section 2, we described two different procedures for inferring
a vector of betting probabilities Π from the inverse odds vector O. The common

|     |     |     |     |     |     |     |     | Modelling |     | football | scores | 25  |
| --- | --- | --- | --- | --- | --- | --- | --- | --------- | --- | -------- | ------ | --- |
expression ‘beating the bookmakers’ may be interpreted in two distinct ways: from a
probabilistic point of view, and from a profitable point of view. According to the first
definition, which is more appealing for statisticians, a bookmaker is beaten whenever
our matches’ probabilities are more favorable than their probabilities. As before, πs
i,m
denotes the betting probability provided by the s-th bookmaker for the m-th game,
with i ∈ ∆ = {‘Win’,‘Draw’,‘Loss’}. Additionally, let Y and Y denote the
|     | m   |     |     |     |     |     |     |     | m1  | m2  |     |     |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
random variables representing the number of goals scored by two teams in the m-th
match. From our model in (3.3), we can compute the following three-way model’s
| posterior | probabilities: |     | p     | =   | P(Y | > Y | ), p | = P(Y  |     | = Y | ), p   | =   |
| --------- | -------------- | --- | ----- | --- | --- | --- | ---- | ------ | --- | --- | ------ | --- |
|           |                |     | Win,m |     | m1  |     | m2   | Draw,m | m1  | m2  | Loss,m |     |
P(Y < Y )foreachm ∈ T ,usingtheresultsoftheSkellamdistributionoutlinedin
| m1  | m2  |     |     | s   |     |     |     |     |     |     |     |     |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
|     |     |     |     |     |     |     |     |     | ˆ   |     | ˆ   |     |
Section3. Infact, Y −Y ∼ PD(γˆ ,γˆ ), whereγˆ = pˆ θ +(1−pˆ )λ and
|     |     | m1  | m2  |     | m1  | m2  |     | m1  | m1 m1 |     | m1 m1 |     |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | ----- | --- | ----- | --- |
|     | ˆ   |     | ˆ   |     |     |     |     |     |       |     |       |     |
γˆ = pˆ θ +(1−pˆ )λ are the convex combinations of the posterior estimates
| m2  | m2 m2 |     | m2  | m2  |     |     |     |     |     |     |     |     |
| --- | ----- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
obtained through the MCMC sampling. Thus, the global average probability of a
| correct | prediction | for | our model |     | may be | defined | as: |     |     |     |     |     |
| ------- | ---------- | --- | --------- | --- | ------ | ------- | --- | --- | --- | --- | --- | --- |
M
|     |     |     |     |     | 1   | (cid:88) (cid:89) |     |      |     |     |     |       |
| --- | --- | --- | --- | --- | --- | ----------------- | --- | ---- | --- | --- | --- | ----- |
|     |     |     |     | p¯= |     |                   | p   | δim, |     |     |     | (5.1) |
i,m
M
m=1i∈∆m
where δ denotes the Kronecker’s delta, with δ = 1 if the observed result at the
|     | im  |     |     |     |     |     | im  |     |     |     |     |     |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
m-th match is i, i ∈ ∆ . This quantity serves as a global measure of performance for
m
comparingthepredictiveaccuracybetweentheposteriormatchprobabilitiesprovided
by the model and those obtained from the bookmakers’ odds. As reported in Table 3,
our model is very close to the bookmakers’ probabilities (Shin’s method and basic
procedure). At a first glance, one may be tempted to say that, according to this
measure, our model does not improve the bookmakers’ probabilities. However, this
index is only an average measure of the predictive power, which does not take into
| account | the possible |     | profits | for the | single | matches. |     |     |     |     |     |     |
| ------- | ------------ | --- | ------- | ------- | ------ | -------- | --- | --- | --- | --- | --- | --- |

26 Egidi et al.
Expected profit (estim. +/− 1 s.e.) Expected profit (estim. +/− 1 s.e.)
0.0 0.1 0.2 0.3 0.4 0.5 0.0 0.1 0.2 0.3 0.4 0.5
Bet365 l Bet365 l
Bwin l Bwin l
Str.A Str.A
l Str.B l Str.B
Interw. l Interw. l
L.brokes l L.brokes l
S.bet l S.bet l
VC Bet l VC Bet l
W.Hill l W.Hill l
(a) Bundesliga (b) Liga
Expected profit (estim. +/− 1 s.e.) Expected profit (estim. +/− 1 s.e.)
0.0 0.2 0.4 0.6 0.8 0.0 0.1 0.2 0.3 0.4 0.5 0.6 0.7
Bet365 l Bet365 l
Bwin l Bwin l
Str.A Str.A
l Str.B l Str.B
Interw. l Interw. l
L.brokes l L.brokes l
S.bet l S.bet l
VC Bet l VC Bet l
W.Hill l W.Hill l
(c) Premier League (d) Serie A
Figure 7: Expected profits (%/100) ± standard errors for the seven bookmakers
considered, for each of the top four European leagues.

|     |     |     | Modelling | football scores | 27  |
| --- | --- | --- | --------- | --------------- | --- |
Table 3: Average correct probabilities p¯ of three-way bets, obtained through our
model, Shin probabilities and basic probabilities (here we take the average of the
seven bookmakers considered). Greater values indicate better predictive accuracy.
|     |                | Model Shin    | Basic  |     |     |
| --- | -------------- | ------------- | ------ | --- | --- |
|     | Bundesliga     | 0.4010 0.4100 | 0.4072 |     |     |
|     | Premier League | 0.4349 0.4516 | 0.4480 |     |     |
|     | La Liga        | 0.4553 0.4584 | 0.4549 |     |     |
|     | Serie A        | 0.4430 0.4554 | 0.4507 |     |     |
According to the second definition, ‘beating the bookmaker’ means earning money by
betting according to our model’s probabilities. One could bet one unit on the three-
way match outcome with the highest expected return (Strategy A) or place different
amounts, basing each bet on the match’s profit variability, as suggested in Rue and
Salvesen (2000) (Strategy B). The expected profits (percentages divided by 100) are
reported in Figure 7, along with their standard errors. Although not explicitly shown
here, gambling with the betting odds probabilities, we would always incur a sure loss.
Conversely, betting with our posterior model probabilities yields high positive returns
| for each league and | each bookmaker. |      |     |     |     |
| ------------------- | --------------- | ---- | --- | --- | --- |
| 6 Discussion        | and further     | work |     |     |     |
We have proposed a new hierarchical Bayesian Poisson model in which the rates
are convex combinations of parameters accounting for two different sources of data:
the bookmakers’ betting odds and the historical match results. We transformed the
inverse betting odds into probabilities and we worked out the bookmakers’ scoring
rates through the Skellam distribution. A wide graphical and numerical analysis for
the top four European leagues has shown a good predictive accuracy for our model,

| 28 Egidi | et al. |     |     |
| -------- | ------ | --- | --- |
and surprising results in terms of expected profits. These results confirm on one hand
that the information contained in the betting odds is relevant in terms of football
prediction; on the other hand that, combining this information with historical data
allows for a natural extension of the existing models for football scores.
References
Baio, G. and M. Blangiardo (2010). Bayesian hierarchical model for the prediction of
| football | results. Journal | of Applied Statistics | 37(2), 253–264. |
| -------- | ---------------- | --------------------- | --------------- |
Cain, M., D. Law, and D. Peel (2002). Is one price enough to value a state-
contingent asset correctly? Evidence from a gambling market. Applied Financial
| Economics | 12(1), 33–38. |     |     |
| --------- | ------------- | --- | --- |
Cain, M., D. Law, and D. Peel (2003). The favourite-longshot bias, bookmaker
margins and insider trading in a variety of betting markets. Bulletin of Economic
| Research | 55(3), 263–273. |     |     |
| -------- | --------------- | --- | --- |
Dixon, M. and M. Robinson (1998). A birth process model for association football
matches. Journal of the Royal Statistical Society: Series D (The Statistician) 47(3),
523–538.
Dixon, M. J. and S. G. Coles (1997). Modelling association football scores and inef-
ficiencies in the football betting market. Journal of the Royal Statistical Society:
| Series C | (Applied Statistics) | 46(2), 265–280. |     |
| -------- | -------------------- | --------------- | --- |
Epstein, E. S. (1969). A scoring system for probability forecasts of ranked categories.
| Journal | of Applied Meteorology | 8(6), 985–987. |     |
| ------- | ---------------------- | -------------- | --- |

|     |     |     |     | Modelling | football scores | 29  |
| --- | --- | --- | --- | --------- | --------------- | --- |
Forrest, D., J. Goddard, and R. Simmons (2005). Odds-setters as forecasters: The
case of english football. International journal of forecasting 21(3), 551–564.
Forrest, D. and R. Simmons (2002). Outcome uncertainty and attendance demand
in sport: the case of english soccer. Journal of the Royal Statistical Society: Series
| D (The | Statistician) | 51(2), 229–241. |     |     |     |     |
| ------ | ------------- | --------------- | --- | --- | --- | --- |
Gelman, A. et al. (2006). Prior distributions for variance parameters in hierarchical
models (comment on article by Browne and Draper). Bayesian analysis 1(3), 515–
534.
Gelman, A., J.B.Carlin, H.S.Stern, andD.B.Rubin(2014). Bayesian data analysis,
| Volume | 2. Chapman | & Hall/CRC | Boca Raton, | FL, USA. |     |     |
| ------ | ---------- | ---------- | ----------- | -------- | --- | --- |
Groll, A. and J. Abedieh (2013). Spain retains its title and sets a new record–
generalized linear mixed models on European football championships. Journal of
| Quantitative | Analysis | in Sports | 9(1), 51–66. |     |     |     |
| ------------ | -------- | --------- | ------------ | --- | --- | --- |
Groll, A., G. Schauberger, and G. Tutz (2015). Prediction of major international soc-
cer tournaments based on team-specific regularized poisson regression: An applica-
tion to the fifa world cup 2014. Journal of Quantitative Analysis in Sports 11(2),
97–115.
Jullien, B., B. Salani´e, et al. (1994). Measuring the incidence of insider trading: a
| comment | on Shin. | Economic Journal | 104(427), | 1418–19. |     |     |
| ------- | -------- | ---------------- | --------- | -------- | --- | --- |
Karlis, D. and I. Ntzoufras (2003). Analysis of sports data by using bivariate Poisson
models. Journal of the Royal Statistical Society: Series D (The Statistician) 52(3),
381–393.

30 Egidi et al.
Karlis, D. and I. Ntzoufras (2009). Bayesian modelling of football outcomes: using
the Skellam’s distribution for the goal difference. IMA Journal of Management
Mathematics 20(2), 133–145.
Koopman, S. J. and R. Lit (2015). A dynamic bivariate poisson model for analysing
and forecasting match results in the english premier league. Journal of the Royal
Statistical Society: Series A (Statistics in Society) 178(1), 167–186.
Koopman, S. J. S., R. Lit, et al. (2017). Forecasting football match results in na-
tional league competitions using score-driven time series models. Technical report,
Tinbergen Institute.
Londono, M. G. and A. R. Hassan (2015). Sports betting odds: a source for empirical
Bayes. Technical report, EAFIT University, Medelln, Colombia.
Maher, M. J. (1982). Modelling association football scores. Statistica Neer-
landica 36(3), 109–118.
McHale, I. and P. Scarf (2011). Modelling the dependence of goals scored by opposing
teams in international soccer matches. Statistical Modelling 11(3), 219–236.
Ntzoufras, I. (2011). Bayesian modeling using WinBUGS, Volume 698. John Wiley
& Sons.
Owen, A. (2011). Dynamic bayesian forecasting models of football match outcomes
with estimation of the evolution variance parameter. IMA Journal of Management
Mathematics 22(2), 99–113.
Rue, H. and O. Salvesen (2000). Prediction and retrospective analysis of soccer
matches in a league. Journal of the Royal Statistical Society: Series D (The Statis-
tician) 49(3), 399–418.

|     |     |     |     | Modelling | football scores | 31  |
| --- | --- | --- | --- | --------- | --------------- | --- |
Shin, H. S. (1991). Optimal betting odds against insider traders. The Economic
| Journal | 101(408), 1179–1185. |     |     |     |     |     |
| ------- | -------------------- | --- | --- | --- | --- | --- |
Shin, H. S. (1993). Measuring the incidence of insider trading in a market for state-
| contingent | claims. The | Economic | Journal 103(420), | 1141–1153. |     |     |
| ---------- | ----------- | -------- | ----------------- | ---------- | --- | --- |
Smith, M. A., D. Paton, and L. V. Williams (2009). Do bookmakers possess supe-
rior skills to bettors in predicting outcomes? Journal of Economic Behavior &
| Organization | 71(2), | 539–549. |     |     |     |     |
| ------------ | ------ | -------- | --- | --- | --- | --- |
Spiegelhalter, D., A. Thomas, N. Best, and D. Lunn (2003). WinBUGS user manual.
Stan Development Team (2016). RStan: the R interface to Stan, version 2.9.0.
ˇ
Strumbelj, E. (2014). On determining probability forecasts from betting odds. Inter-
| national | journal of forecasting |     | 30(4), 934–943. |     |     |     |
| -------- | ---------------------- | --- | --------------- | --- | --- | --- |
