A market-calibrated accelerated failure time model for
in-play football forecasting
Lawrence Clegg* , Zixing Song , John Cartlidge
School of Engineering Mathematics and Technology, University of Bristol, UK
{lawrence.clegg, zixing.song, john.cartlidge}@bristol.ac.uk
*Correspondingauthor
Abstract—In-playfootballforecastingmodelshavestruggledtomatchtheaccuracyofbettingexchangeprices,
whichaggregateinformationfrommanymarketparticipants.Weclosethisgapbycombiningtwoextensionstoa
Weibullacceleratedfailuretimemodel:calibratingteamstrengthparameterstoBetfairExchangepricesatkick-off
tocapturepre-matchmarketinformation,andincludingpost-shotexpectedgoalsasatime-varyingcovariateto
capturein-playinformation.Thecalibrationapproach,wherewejointlyfitteam-strengthparametersto1X2and
over/underbettingmarketsviasquared-errorminimisation,appliestoanyintensity-basedgoalarrivalmodeland
enablesstrongerin-playforecasting.Evaluatedacross140EnglishPremierLeaguematchesatminuteintervals,the
calibratedmodelalmostmatchesBetfair’sclassificationaccuracy(70.2%versus70.6%)whileretaininginterpretable
team-levelparametersandcovariateeffects.Acomparisonwithtwoalternativecontinuous-timescoringmodels,
bothcalibratedtothesamepre-matchodds,confirmsthatmarketcalibrationisthedominantdriverofpredictive
accuracy.AbettingsimulationagainstBetfairin-playoddsyieldsa4.5%returnoninvestment(Sharperatio5.94)
over17,458bets,suggestinganinefficiencywithinin-playfootballmarkets.
Keywords:goalarrivals;survivalanalysis;Weibulldistribution;soccer;PremierLeague;betting
1 Introduction
The prediction of association football match outcomes attracts considerable interest from the sports analytics
and betting communities. In-play betting, where bettors use observed match events to update their forecasts
during a match, now commands around 60% of the sports betting market.1 Betting exchanges such as Betfair
Exchange (and prediction markets) have substantial in-play liquidity for elite-level football matches, with some
bettors placing thousands of bets per match as they react to match events and market dynamics. Live data feeds
from providers such as Stats Perform—whose Opta brand collects over 1 billion unique data points annually across
1 https://www.mordorintelligence.com/industry-reports/online-sports-betting-market
1
6202
yaM
51
]PA.tats[
1v66061.5062:viXra

more than 20 sports and 3,900 competitions2—enable fully automated betting strategies in these markets. While
association football is the most widely played and watched sport globally, forecasting match outcomes in-play
presents clear challenges: the sport is inherently low-scoring, with less than three goals per match on average, and
matches can result in draws, creating a three-way outcome classification problem.
Pre-match forecasting has a long history, from early Poisson models (Maher, 1982) to bivariate extensions
(Boshnakov et al., 2017; Dixon and Coles, 1997; Karlis and Ntzoufras, 2003) and machine learning approaches
(Bunker et al., 2024). However, these methods do not address in-play updating. In higher-scoring sports, within-
match updating is more straightforward: tennis models update win probabilities point-by-point (Klaassen and
Magnus, 2003; Kovalchik and Reid, 2019) and basketball models simulate possession-by-possession (Štrumbelj and
Vračar, 2012). In football, goals are sufficiently rare that models must extract signal from non-scoring events to
update forecasts meaningfully between goals.
A growing body of in-play work addresses this challenge. Robberechts et al. (2021) model scoring intensity
as a Poisson process conditioned on many match-event covariates, including expected threat, attacking passes,
and duel success rates. Their pre-match baseline, however, rests on a single Elo rating differential, which captures
relative strength but offers no team-specific attack or defence decomposition: two fixtures with the same Elo gap
are assigned identical pre-match expected goals, regardless of the teams’ scoring rates. Other notable point-process
approaches (Dixon and Robinson, 1998; Maia et al., 2026; Volf, 2009; Zou et al., 2020) model arrivals directly, but
condition on score state, red cards, and time effects alone, drawing little signal from shot-level or event-derived
data between goals.
Leriou and Ntzoufras (2025) model goal inter-arrival times directly, via a Weibull accelerated failure time
model. A gap-time formulation provides a natural basis for simulating match progressions, and a fitted shape
parameteraboveunitycapturestheriseinscoringrateasmatchesprogress.Theirmodelachievesprecisein-sample
league reconstruction and its structure admits a straightforward extension to in-play covariates, which they leave
as future work.
A further limitation shared by all of the above models is their comparatively weak performance relative to
bettingmarkets.Predictionmarketsaggregatedispersedinformationfrommanyparticipantsintoefficientforecasts
(Wolfers and Zitzewitz, 2004), and football betting odds in particular have been shown to be highly accurate
predictors of match outcomes. Wunderlich (2025) demonstrates across nearly 100,000 matches that bookmaker
odds outperform methods based on average points, goals, and Elo ratings in predicting both match winners and
2 https://www.statsperform.com/resource/opta-by-stats-perform-global-leader-ai-sports-data-analytics/
2

team-level goal totals. Yet no in-play forecasting model has incorporated pre-match market prices, leaving the
accuracy of in-play forecasts constrained by their pre-match baseline.
The most relevant work in this respect is that of Egidi et al. (2018), who invert bookmaker 1X2 odds through
the Skellam distribution to recover match-level home and away Poisson means, then combine these with historical
attack–defence estimates via a per-match convex combination with a Bayesian-estimated mixing weight. Applied
to the top four European leagues, the model yields positive expected returns under an EV-betting strategy and
predictive accuracy close to bookmaker odds. However, it models only final scores, with no in-play updating, and
theconvex-combinationformconstrainsthecalibratedratetoliebetweenthehistoricalandodds-impliedestimates
rather than fitting freely to market prices.
Two limitations motivate the work we present. First, the Weibull gap-time framework of Leriou and Ntzoufras
(2025) has not been applied in-play, despite the authors explicitly proposing this as future work and the structure
admitting in-play covariates by design. Second, pre-match baselines estimated from historical data alone are
substantially less accurate than market prices, constraining in-play performance from the outset.
Inthispaper,weaddressbothlimitationsbyextendingtheWeibullacceleratedfailuretimemodelwithin-play
covariates and pre-match calibration. We adopt half-specific shape parameters and incorporate post-shot expected
goals (PSxG) as a time-varying covariate, capturing shot volume and quality beyond what the score alone reflects.
Toclosetheinformationgapwiththemarket,wecalibratethemodel’sscoring-rateparameterstoBetfairExchange
prices at kick-off. We use the term calibration throughout in the sense of financial model calibration, where one
selects parameters to reproduce observed market prices, as opposed to probability calibration.
We evaluate all models against Betfair Exchange in-play prices across 140 matches from the second half of
the 2024–25 season, using log-loss, Ranked Probability Score, and classification accuracy at minute intervals. The
calibrated Weibull model matches Betfair Exchange classification accuracy while retaining interpretable team-level
parameters and in-play covariate effects. We compare against the Bayesian birth process of Zou et al. (2020) and
the Cox process of Maia et al. (2026), both calibrated to the same pre-match odds. The calibrated Weibull and
Maia models perform similarly, and both outperform the Zou model, confirming that calibration to market prices
is the dominant driver of predictive accuracy. A betting simulation with the calibrated Weibull model against
Betfair in-play odds yields 4.5% ROI with Kelly staking (Sharpe ratio 5.94) over 17,458 bets, providing evidence
that the model captures predictive information not fully reflected in exchange prices.
3

2 Related work
Considering pre-match forecasting, early work on score distributions (Moroney, 1956; Reep and Benjamin, 1968)
concludedthePoissonmodelwasinadequate,favouringtheNegativeBinomial.However,Maher(1982)demonstrated
that a Poisson regression model with team-specific attack and defence parameters could adequately describe
match scores, establishing a framework for subsequent forecasting models. Notable extensions to this framework
includeincorporatingtime-varyingteamstrengthswithalow-scoredependencecorrection(DixonandColes,1997),
using a bivariate Poisson model with diagonal inflation to better capture draws (Karlis and Ntzoufras, 2003), and
implementing a Weibull count process with copula-induced dependence (Boshnakov et al., 2017). Player data has
been used to forecast match outcomes, with Holmes and McHale (2024) introducing a Skellam regression approach
that uses player ratings with positional interactions. Machine learning methods have also been applied to predict
outcomes, with gradient-boosted tree models demonstrating competitive performance (Bunker et al., 2024).
Scoring rates are known to rise through the course of a match (Ayana et al., 2025), and trailing teams have
an elevated scoring rate in the second half (Silva and Swartz, 2016). Dixon and Robinson (1998) first introduced
a bivariate non-homogeneous Poisson birth process in which home and away goal rates depend on the current
scoreline. Volf (2009) extended this to a semi-parametric Cox model with a non-parametric baseline intensity for
each team, estimated directly from observed goal times, allowing scoring rates to vary continuously over match
time rather than being piecewise-constant between score changes. Titman et al. (2015) took a different approach
and jointly modelled goals and bookings as an eight-dimensional counting process under Weibull proportional
hazards, finding that red cards sharply alter scoring rates but yellow cards do not, and that home scoring rates fall
once the home team leads. Each of these models accounts for the evolving match state, yet assumes team-ability
parameters remain fixed throughout.
Building on the birth process framework of Dixon and Robinson (1998), Zou et al. (2020) update team scoring
intensities in-play via conjugate Gamma posteriors as goals are observed, without consideration of the information
contained in shots, cards, and other match events that might foreshadow goals.
Robberechts et al. (2021) address this limitation by treating scoring intensity as a temporal stochastic process
with regression weights that evolve throughout the match. Beyond score and time, they incorporate expected
threat (Singh, 2019), attacking passes, duel success rates, and cards, enabling win probability to respond to shifts
in momentum before goals are scored. However, their use of Elo ratings as the pre-match baseline captures only
4

relative team strength, precluding the matchup-specific attack–defence decomposition needed for informative
scoreline forecasts.
Following the shift towards greater use of in-play covariates, Klemp et al. (2021) evaluated the incremental
value of 18 performance indicators—including shots, passes, space control, and running distance—for match
outcome prediction. Using an ordered logistic regression to forecast second-half results, they found that first-half
goalsaddednosignificantpredictivevalueforsecond-halfoutcomesoncepre-matchbookmakeroddswereincluded.
More recently, Maia et al. (2026) treat goal arrivals as Cox processes with dynamic regressors for score
differential, red-card difference, a half-time indicator, and the log-ratio of pre-match market values. They find that
a team’s scoring intensity drops by over 30% upon receiving a red card, and trailing teams exhibit 10–20% higher
intensity. Although they provide a general structure for incorporating in-play covariates into goal intensity models,
they do not explore more informative features, such as shots.
3 Data
We collect data from several sources for four English Premier League seasons 2021–25 inclusive. WhoScored.com
records a variety of timestamped match events, from which we extract goal arrival times, red card events, and
injury time added. For shot-level detail, we use FBref.com, which provides post-shot expected goals (PSxG): the
probability a shot results in a goal given its location, context, placement, and goalkeeper positioning.
Betfair Exchange freely provides minute-by-minute historical data for football markets, recording the last
tradedpriceforeachoutcome.Asacrudeestimateofexecutableodds,weusethepricerecordedtwominutesafter
each evaluation minute, allowing the market time to absorb any recent events.
Of the 1,520 scheduled fixtures, three with missing data are excluded. The remaining 1,517 are split into 1,377
training and 140 evaluation matches. The evaluation set comprises all fixtures from gameweek 25 onwards in the
2024–25 season.
4 A Weibull accelerated failure time model
Leriou and Ntzoufras (2025) introduce a Weibull accelerated failure time (AFT) model (Kalbfleisch and Prentice,
2011) for goal inter-arrival times using match data from the English Premier League 2018–19 season. Rather than
addressing “How many goals will be scored?”, they use the time between successive goals to answer “When will a
5

goal be scored?” such that in a match between home team 𝐻 and away team 𝐴, goal arrival times follow:
|     |     |     | 𝑇 ∼Weibull(𝛾,𝜆 | ),  |     | (1) |
| --- | --- | --- | -------------- | --- | --- | --- |
|     |     |     | 𝐻              | 𝐻   |     |     |
|     |     |     | 𝑇 ∼Weibull(𝛾,𝜆 | ).  |     | (2) |
|     |     |     | 𝐴              | 𝐴   |     |     |
The shape parameter 𝛾 governs how goal probability evolves over time. When 𝛾 >1, the hazard increases with
time, making goals more probable the longer the scoreline stays the same. The authors found a posterior mean
of 1.13 with a 95% posterior interval ranging from 1.078 to 1.186, indicating that goal-scoring rate increases as
matches progress. They also fit a model with a score-state-dependent shape parameter that achieved a superior fit
| as measured | by the Deviance | Information | Criterion (DIC | =10,870 | vs. 11,010): |     |
| ----------- | --------------- | ----------- | -------------- | ------- | ------------ | --- |
⎧
⎪⎪⎪⎪⎪⎪⎪⎨
|     |     |     | 0.943 | if team is leading, |     |     |
| --- | --- | --- | ----- | ------------------- | --- | --- |
|     |     |     | 𝛾 =   |                     |     | (3) |
|     |     |     | 1.044 | if match is tied,   |     |     |
⎪⎪⎪⎪⎪⎪⎪⎩1.731
if team is trailing.
The sharply increased hazard for the trailing team reflects increased attacking urgency.
To determine 𝜆 and 𝜆 , the “standard vanilla formulation” of Karlis and Ntzoufras (2003) is used:
|     | 𝐻   | 𝐴   |     |     |     |     |
| --- | --- | --- | --- | --- | --- | --- |
logE[𝑇
|     |     |     | 𝐻 ]=𝜇+𝛽 | home +𝑎 𝐻 | +𝑑 𝐴 , | (4) |
| --- | --- | --- | ------- | --------- | ------ | --- |
logE[𝑇
|     |     |     | 𝐴 ]=𝜇+𝑎 | 𝐴 +𝑑 𝐻 , |     | (5) |
| --- | --- | --- | ------- | -------- | --- | --- |
where 𝜇 is the intercept, 𝛽 captures home advantage, and each team 𝑘 has attacking ability 𝑎 and defensive
home 𝑘
ability𝑑 .Lowerattackingparametersindicateastrongerattack(shorterexpectedtimetoscore);higherdefensive
𝑘
parametersindicateastrongerdefence(longerexpectedtimeforopponenttoscore).Foridentifiability,sum-to-zero
∑︀ ∑︀
| constraints | are imposed: | 𝑎 = | 𝑑 =0. |     |     |     |
| ----------- | ------------ | --- | ----- | --- | --- | --- |
|             |              | 𝑘 𝑘 | 𝑘 𝑘   |     |     |     |
For the half-time interval, they found that treating time as continuous rather than censoring and resetting at
the 45th minute yielded a better fit (DIC 11,010 vs. 11,070). They also investigated dependence between goal
arrival times using a Marshall–Olkin bivariate Weibull distribution and random effects models, but found no
| improvement | over the independent | Weibull | model. |     |     |     |
| ----------- | -------------------- | ------- | ------ | --- | --- | --- |
We estimate all parameters by maximising the Weibull likelihood over interval-censored goal times, in contrast
to the Bayesian approach with low-informative priors of Leriou and Ntzoufras (2025), and use BIC for model
6

comparison. We fit this model on 1,377 in-sample matches from four EPL seasons (2021–25), using the score-
state-dependent shape parameters of Equation 3. The intercept 𝜇=4.09 closely matches Leriou and Ntzoufras’s
estimate of 4.03, and we obtain 𝛽 =−0.12 compared to their −0.19. We now describe our adaptations for
home
in-play prediction.
5 Adaptation for in-play prediction
We generate in-play forecasts by Monte Carlo simulation: at each prediction point, we sample 10,000 match
completions from the current minute to full time, conditioning on the observed score and elapsed time. Outcome
probabilities are obtained from the proportions of home wins, draws, and away wins across simulations. We also
apply several adaptations to the base model: time-decaying team strengths that evolve across gameweeks, half-
specific shape parameters, a conditional sampling mechanism for the Weibull distribution, and in-play covariates
that update the scoring rate as events occur.
5.1 Time decay
The performance of afootballteam notoriously varies throughout aseason due to tacticaladjustments, managerial
changes, injuries and transfers. While Leriou and Ntzoufras (2025)’s choice of static team strength parameters is
appropriate for validation of the accelerated failure time approach within a single season, we use a larger dataset
and hence re-estimate team parameters after each gameweek using all previous matches.
Weimplementexponentialtimedecaytocapturetheevolutionofteamstrengths.Specifically,ateachgameweek,
all previous matches are weighted by
(︂ )︂
𝑑
𝑤 =exp −𝜉· 𝑘 , (6)
𝑘 3.5
where 𝑑 is the number of days elapsed since match 𝑘, and division by 3.5 converts to half-weeks.
𝑘
We use 𝜉 =0.0065 per half-week following Dixon and Coles (1997), who optimised this value by maximising
predictive log-likelihood on match outcomes. This yields a half-life of approximately one year.
7

Table1:Modelcomparisonforhazardspecification.
|     |     |     | Model                   | 𝑘 ΔBIC   |     |
| --- | --- | --- | ----------------------- | -------- | --- |
|     |     |     | Score-state𝛾 (baseline) | 3 0.0    |     |
|     |     |     | Single𝛾                 | 1 −16.7  |     |
|     |     |     | Half-specific𝛾          | 2 −302.9 |     |
ΔBICrelativetobaseline(BIC=41,629);negativeindicatesimprovement.
Table2:Parameterestimatesforthehalf-specific𝛾 model.
|     |     | Parameter | Estimate SE | 95%ConfidenceInterval |     |
| --- | --- | --------- | ----------- | --------------------- | --- |
|     |     | 𝛾 1H      | 0.983 0.015 | [0.953,1.012]         |     |
|     |     | 𝛾         | 1.395 0.036 | [1.325,1.465]         |     |
2H
| 5.2 Second | half | scoring |     |     |     |
| ---------- | ---- | ------- | --- | --- | --- |
Leriou and Ntzoufras (2025) found that treating the half-time interval as continuous (rather than censoring at the
end of the first half) yielded a better fit. However, their score-state-dependent 𝛾 does not account for systematic
differences in scoring patterns between halves. When we re-estimate the score-state gammas on our data, the
sharp differentiation between leading, tied, and trailing states is not replicated: 𝛾 leading = 1.19, 𝛾 tied = 1.19,
𝛾 =1.21. A single 𝛾 achieves better BIC than the freely estimated three-gamma model (ΔBIC = −16.7).
trailing
Furthermore, we find strong evidence for a half-specific effect. The estimated shape parameters are 𝛾 =0.98
1H
and 𝛾 2H =1.40 (Table 2), indicating the hazard increases substantially faster in the second half. This specification
yields a BIC improvement of 302.9 over the score-state-dependent specification (Table 1).
| 5.3 Conditional |     | Weibull |     |     |     |
| --------------- | --- | ------- | --- | --- | --- |
To adapt the framework for in-play prediction, we first consider that the Weibull distribution is not memoryless:
the probability of a goal in the next minute depends on how long the current scoreline has persisted. We must
therefore condition on the time 𝑠 elapsed since the last goal (or kickoff). Following Kleinbaum and Klein (2012),
| we sample | 𝑇 −𝑠|𝑇 >𝑠 | via inverse transform: |          |     |     |
| --------- | --------- | ---------------------- | -------- | --- | --- |
|           |           |                        | (︂ )︂1/𝛾 |     |     |
𝑠𝛾 −log(𝑈)
|     |     | 𝑇 =       | +   | −𝑠, 𝑈 ∼Uniform(0,1). | (7) |
| --- | --- | --------- | --- | -------------------- | --- |
|     |     | remaining | 𝜆   |                      |     |
Since we simulate from the current minute to full time, we must estimate the match endpoint, which depends
on stoppage time added by the referee at the end of each half. While Leriou and Ntzoufras (2025) sample total
stoppage uniformly from [3,7] minutes, we use half-specific means computed exclusively from the 240 training
8

   
   
   
   
   
             
 0 D W F K  P L Q X W H
 H X O D Y  H Y L W D O X P X &
 $ U V H Q D O  J R D O V  $ U V H Q D O  3 6 [ *
 ( Y H U W R Q  J R D O V  ( Y H U W R Q  3 6 [ *
Figure1:CumulativegoalsandPSxGforArsenalvs.Everton(2–1,19May2024)againstthepopulationmeanPSxG.Thedotted
lineindicatesthepopulationmeanPSxGtrajectory,estimatedfromthetrainingdata.
matches preceding the evaluation period: 3.1 minutes for the first half and 6.2 for the second. We restrict this
computation to the same-season data because of FIFA’s 2023 effective playing time directive, which caused
substantial differences in stoppage across seasons. Although approaches to estimating stoppage time during a
match exist (see Watanabe et al., 2015), the simple mean performs comparably to an oracle that knows the true
match duration on our evaluation set (log-loss 0.737 vs. 0.737, accuracy 66.5% vs. 66.6%).
When simulating from the first half, the survival time resets to zero at the half-time transition. Leriou and
Ntzoufras (2025) find that treating goal arrivals as a continuous process across halves is preferable to censoring
at half-time, a finding we corroborate on our dataset (ΔBIC = 184 for the censored model). However, because
our half-specific extension assigns different shape parameters to each half (𝛾 and 𝛾 ), the conditional Weibull
1H 2H
inverseCDF,whichassumesaconstantshapethroughoutthesurvivalperiod,cannotbeapplieddirectlyacrossthe
boundary. Since 𝛾^ =0.98 is not significantly different from 1 (95% CI [0.95,1.01]), the first half is approximately
1H
memoryless: we reset the elapsed-time clock to zero at the half-time boundary and lose negligible information,
while still applying 𝛾^ for sampling within the first half itself.
1H
5.4 Shot quality
Shots provide richer information than goals alone, but vary widely in scoring potential—a long-range effort and
a six-yard chance contribute equally to a shot count despite very different conversion probabilities. The idea of
weighting each shot by its estimated scoring probability dates to Pollard and Reep (1997), who modelled this
probability via logistic regression on shot location and context; now termed expected goals (xG). The metric has
sincebeenrefined,notablyaspost-shotexpectedgoals(PSxG),whichrefinesxGusingtheobservedshottrajectory
9

Table3:Nestedcovariatemodelcomparison.Teamparameters(𝜇,𝛽 home ,𝑎 𝑘 ,𝑑 𝑘 )arefixedfromthefirstestimationstage;shape
andcovariateparametersarejointlyestimated.Standarderrorsinparentheses.
|     |     | M0 M1     | M2   | M3   |     |
| --- | --- | --------- | ---- | ---- | --- |
|     | 𝛾^  | 1.00 1.00 | 1.01 | 1.01 |     |
1H
|     | 𝛾^  | 1.40 1.40 | 1.43 | 1.41 |     |
| --- | --- | --------- | ---- | ---- | --- |
2H
|     | 𝛽^  | — −0.41(0.06) | −0.38(0.06) | −0.36(0.06) |     |
| --- | --- | ------------- | ----------- | ----------- | --- |
red
𝛽^
|     | goals | — — | −0.07(0.01) | —   |     |
| --- | ----- | --- | ----------- | --- | --- |
𝛽^
|     | psxg       | — —         | —        | −0.10(0.02) |     |
| --- | ---------- | ----------- | -------- | ----------- | --- |
|     | 𝑘          | 2 3         | 4        | 4           |     |
|     | ΔBIC       | 0.0 −37.1   | −49.4    | −53.4       |     |
|     | LRT𝑝-value | — 7.0×10−12 | 2.3×10−6 | 2.9×10−7    |     |
Covariates:𝛽 =redcarddifference;𝛽 =goalsdeviationfrompopulationmean;𝛽psxg =PSxGdeviationfrompopulation
| red |     | goals |     |     |     |
| --- | --- | ----- | --- | --- | --- |
mean.ΔBICrelativetoM0(BIC=29,883);LRTtestsM0→M1,M1→M2,andM1→M3.
(specifically, the ball’s end location) and is defined only for shots on target; off-target shots contribute zero. Let
𝑠 denote the PSxG of team 𝑘’s 𝑗-th shot at minute 𝑡 . The cumulative PSxG process
| 𝑘,𝑗 |     |     | 𝑗   |     |     |
| --- | --- | --- | --- | --- | --- |
∑︁
|     |     | 𝑆 (𝑡)= | 𝑠   |     | (8) |
| --- | --- | ------ | --- | --- | --- |
|     |     | 𝑘      | 𝑘,𝑗 |     |     |
𝑗:𝑡𝑗≤𝑡
is the running total from kick-off; we apply no within-match windowing or decay. Since 𝑆 𝑘 (𝑡) grows with 𝑡, we
𝑆¯(𝑡),
subtract an estimated linear baseline obtained by regressing 𝑆 (𝑡) on 𝑡 across all team-matches in the 1,377
𝑘
| training matches. | The PSxG deviation | covariate is |     |     |     |
| ----------------- | ------------------ | ------------ | --- | --- | --- |
(𝑡)−𝑆¯(𝑡).
|     |     | 𝑥 PSxG,𝑘 (𝑡)=𝑆 | 𝑘   |     | (9) |
| --- | --- | -------------- | --- | --- | --- |
Positivevaluesindicateabove-typicalshotqualityforthematchstage.Figure1illustratesthisforArsenal’s2–1win
over Everton on 19 May 2024, where Arsenal’s cumulative PSxG runs well above the population mean throughout
the second half. At prediction minute 𝑀, 𝑥 PSxG,𝑘 (𝑀) is held fixed across all Monte Carlo paths; future shots are
not simulated. We define a similar covariate for cumulative goals, evaluated alongside PSxG in Section 5.5.
5.5 Covariates
Leriou and Ntzoufras (2025) identify the incorporation of in-play covariates within their model as a primary
direction for future work. The scoreline is the most fundamental in-play variable: both Leriou and Ntzoufras
(2025) and Maia et al. (2026) find that trailing teams have elevated goal-scoring rates. However, as discussed in
Section 5.2, we do not replicate this score-state differentiation; half-specific effects dominate instead. With access
to event-level data, we include two covariates: the PSxG deviation defined in Section 5.4 and red cards.
10

| To incorporate | covariates, | we extend the log-expected | time equations: |      |      |
| -------------- | ----------- | -------------------------- | --------------- | ---- | ---- |
|                |             | logE[𝑇 ]=𝜇+𝛽               | +𝑎 +𝑑           | +𝛽⊤x | (10) |
|                |             | 𝐻                          | home 𝐻 𝐴        | 𝐻    |      |
|                |             | logE[𝑇 ]=𝜇+𝑎               | +𝑑 +𝛽⊤x         |      | (11) |
|                |             | 𝐴                          | 𝐴 𝐻 𝐴           |      |      |
where x is a vector of covariate values accumulated from match start to the current prediction time.
Redcards,thoughrare,substantiallyaffectmatchdynamics.Maiaetal.(2026),with3,039matchescontaining
715 red cards, report a 30% reduction in goal intensity for a team at a player disadvantage. Leriou and Ntzoufras
(2025) found only weak evidence given their smaller sample of 380 matches with 47 red cards. Our training set of
1,377 matches contains 175 red cards. We encode the red card difference (own minus opponent) so that positive
| values indicate | a player advantage. |     |     |     |     |
| --------------- | ------------------- | --- | --- | --- | --- |
Table 3 reports a nested model comparison. Red cards alone yield the largest single-covariate improvement
(𝛽^
(ΔBIC =−37.1; M1), with the negative coefficient =−0.41) indicating that a team with a player advantage
red
scores sooner on average. Adding a deviation covariate further improves the fit: both deviation goals (M2) and
deviationPSxG(M3)aresignificantbyLRT,withnegativecoefficientsconfirmingthatsustainedattackingpressure
shortens expected goal arrival times. Including PSxG deviation achieves the best BIC (ΔBIC =−53.4), consistent
withthefactthatgoalsarediscreteandrare,whereasPSxGprovidesamoregranularmeasureofattackingoutput.
The jointly estimated shape parameters shift negligibly across all specifications (Table 3), confirming that the
half-specific hazard structure is robust to covariate inclusion. At each prediction minute 𝑀, we draw 𝑁 =10,000
Monte Carlo paths and take the win/draw/loss proportions; Algorithm 1 describes the exact process.
| 6 Evaluation | metrics |     |     |     |     |
| ------------ | ------- | --- | --- | --- | --- |
Weevaluateeachmodel’sperformanceusingthreecomplementarymetricsoverthepredictedprobabilitydistribution
p=(𝑝 ,𝑝 ,𝑝 ). The Ranked Probability Score (RPS) measures the accuracy of cumulative probability forecasts
| 𝐻 𝐷 𝐴 |     |     |     |     |     |
| ----- | --- | --- | --- | --- | --- |
(Epstein, 1969):
|     |     |     | ⎛     | ⎞2  |     |
| --- | --- | --- | ----- | --- | --- |
|     |     |     | 2 𝑖 𝑖 |     |     |
1∑︁ ∑︁ ∑︁
|     |     | RPS= | 𝑝 − 𝑎 | ,   | (12) |
| --- | --- | ---- | ----- | --- | ---- |
|     |     |      | ⎝ 𝑗   | 𝑗⎠  |      |
2
𝑖=1 𝑗=1 𝑗=1
where outcomes are ordered as home win, draw, away win, and 𝑎 =1 if outcome 𝑗 occurred, 0 otherwise. RPS
𝑗
is standard in football forecasting (see Constantinou and Fenton, 2012) because it penalises predictions further
from the true outcome more heavily than those nearby. However, Wheatcroft (2021) argues this “sensitivity to
11

Algorithm 1 In-play Monte Carlo forecast at minute 𝑀 with 𝑁 =10,000 paths.
Require: prediction minute 𝑀; number of paths 𝑁; score (𝑔 ,𝑔 ); elapsed time 𝑠 since the last goal (or kickoff if none);
𝐻 𝐴
log-expectedgoal-arrivaltimes𝜂 =𝜇+𝛽 +𝑎 +𝑑 +𝛽⊤x and𝜂 =𝜇+𝑎 +𝑑 +𝛽⊤x (Eqs.10–11);half-specific
|         |                            | 𝐻   | home 𝐻 | 𝐴 𝐻 | 𝐴 𝐴 𝐻 | 𝐴   |
| ------- | -------------------------- | --- | ------ | --- | ----- | --- |
| shapes𝛾 | ,𝛾 ;meanstoppagetimes𝑈1,𝑈2 |     |        |     |       |     |
1H 2H
𝜆( 𝑞)←(Γ(1+1/𝛾𝑞)e−𝜂𝑘)𝛾𝑞,
| 1:  |     | 𝑘∈{𝐻,𝐴}, | 𝑞∈{1H,2H} |     |     |     |
| --- | --- | -------- | --------- | --- | --- | --- |
𝑘
| 2: for𝑖=1,...,𝑁 | do     |     |     |     |     |     |
| --------------- | ------ | --- | --- | --- | --- | --- |
| 3: (ℎ,𝑎,𝑠˜)←(𝑔  | ,𝑔 ,𝑠) |     |     |     |     |     |
𝐻 𝐴
| 4: if | 𝑀 <45+𝑈1 then |     |     |     |     |     |
| ----- | ------------- | --- | --- | --- | --- | --- |
5: 𝑡rem←45+𝑈1−𝑀
|     | (ℎ,𝑎)←SimulateHalf(ℎ,𝑎,𝑠˜,𝛾 |     | ,𝜆( 1H),𝜆( 1H),𝑡rem) |     |     |                     |
| --- | --------------------------- | --- | -------------------- | --- | --- | ------------------- |
| 6:  |                             | 1H  | 𝐻 𝐴                  |     |     |                     |
| 7:  | 𝑠˜←0                        |     |                      |     |     | ◁𝛾 1H ≈1⇒memoryless |
8: endif
9: 𝑡rem←90+𝑈2−max(𝑀,45+𝑈1)
| 10: (ℎ𝑖,𝑎𝑖)←SimulateHalf(ℎ,𝑎,𝑠˜,𝛾 |     | ,𝜆( | 2H),𝜆( 2H),𝑡rem) |     |     |     |
| --------------------------------- | --- | --- | ---------------- | --- | --- | --- |
|                                   |     | 2H  | 𝐻 𝐴              |     |     |     |
11: endfor
|                                    | ∑︀              |         | ∑︀        |            |      |     |
| ---------------------------------- | --------------- | ------- | --------- | ---------- | ---- | --- |
| 12: return𝑝                        | 𝐻 = 1 1[ℎ𝑖>𝑎𝑖], | 𝑝 𝐷 = 1 | 1[ℎ𝑖=𝑎𝑖], | 𝑝 𝐴 =1−𝑝 𝐻 | −𝑝 𝐷 |     |
|                                    | 𝑁 𝑖             | 𝑁       | 𝑖         |            |      |     |
| 13: functionSimulateHalf(ℎ,𝑎,𝑠,𝛾,𝜆 |                 | ,𝜆      | ,𝑡rem)    |            |      |     |
𝐻 𝐴
14: while𝑡rem>0do
| 15: | Independentlysample𝜏 | 𝑘 from𝑇 𝑘 | −𝑠|𝑇 𝑘 >𝑠viaEq.7,for𝑘∈{𝐻,𝐴} |     |     |     |
| --- | -------------------- | --------- | --------------------------- | --- | --- | --- |
| 16: | 𝜏*←min(𝜏 𝐻 ,𝜏 𝐴 )    |           |                             |     |     |     |
| 17: | if 𝜏*>𝑡rem thenbreak |           |                             |     |     |     |
| 18: | endif                |           |                             |     |     |     |
| 19: | (ℎ,𝑎)←(ℎ,𝑎)+(1[𝜏     | ≤𝜏 ], 1[𝜏 | <𝜏 ])                       |     |     |     |
|     |                      | 𝐻 𝐴       | 𝐴 𝐻                         |     |     |     |
𝑡rem←𝑡rem−𝜏*
| 20: | 𝑠←0; |     |     |     |     |     |
| --- | ---- | --- | --- | --- | --- | --- |
21: endwhile
22: return(ℎ,𝑎)
23: endfunction
distance” provides no practical benefit, finding that log-loss identifies superior forecasters more efficiently. Hence,
we also report log-loss, −log𝑝 where 𝑦∈{𝐻,𝐷,𝐴} denotes the realised outcome. Unlike RPS, log-loss considers
𝑦
only the probability assigned to the outcome and penalises confident incorrect predictions severely. We also report
| classification | accuracy, though | this discards | probabilistic | information. |     |     |
| -------------- | ---------------- | ------------- | ------------- | ------------ | --- | --- |
We evaluate forecasts at every minute throughout each match, from minute 0 (pre-match) to the final whistle
as determined by the last recorded event. We report aggregate metrics across all evaluation points; we also plot
log-loss by minute, revealing how forecast accuracy evolves as match information accumulates and match-time
| remaining    | decreases. |           |     |     |     |     |
| ------------ | ---------- | --------- | --- | --- | --- | --- |
| 7 Calibrated | team       | strengths |     |     |     |     |
Leriou and Ntzoufras (2025) achieve an out-of-sample agreement rate of 70.5% for binary outcomes (win-or-loss
versus draw) when predicting the second half of the 2018–19 EPL season from the first, and reconstruct the same
season’s final league table to within 1.4 positions in-sample. However, the betting market is widely recognised as
12

    
    
    
    
    
    
            
 7 R W D O  J R D O V
 Q R L W U R S R U 3
 8 Q F D O L E U D W H G
 & D O L E U D W H G
 % H W I D L U   2  8 
 ( P S L U L F D O
Figure2:Total-goalsdistributionacrossthe𝑁 = 140calibratedmatches.Barsshow,lefttoright:uncalibratedWeibullsim-
ulations,calibratedWeibullsimulations,Betfairover/under-impliedprobabilities,andempiricalseasonproportions(hatched).
Simulatedvaluesaggregate10,000simulationspermatch;thefinalbucketaggregatesfiveormoregoals.
the most accurate pre-match forecaster (Forrest et al., 2005; Štrumbelj and Robnik-Šikonja, 2010; Wunderlich,
2025): on our evaluation set, the uncalibrated Weibull achieves 56.4% pre-match accuracy versus 61.4% for Betfair.
To analyse the model’s effectiveness at forecasting in-play, we calibrate the team strength parameters so that
pre-match forecasts are approximately the same as those from Betfair.
To do this, we utilise the over/under markets where bettors wager on whether the total number of goals in a
match exceeds a given threshold. For example, ‘over 2.5 goals’ pays out if three or more goals are scored. These
markets provide direct estimates of the goals distribution: prices at thresholds 𝑔∈{0.5,1.5,2.5,3.5,4.5} give the
market-implied probability 𝑃(𝐺>𝑔) for total goals 𝐺, and collectively these five values determine the probability
of each scoreline.
These additional probabilities resolve an identifiability issue: match outcome probabilities alone are consistent
with many combinations of (𝜆 ,𝜆 ) at different absolute scoring levels. Over/under thresholds fix the total
𝐻 𝐴
scoring rate, yielding a unique solution. Denoting the log-expected scoring times 𝜂 =𝜇+𝛽 +𝑎 +𝑑 and
𝐻 home 𝐻 𝐴
13

 + R P H
 $ Z D \
|     |        |        |                               |  & U \ V W D O  3 D O D F H |            |            |     |
| --- | ------ | ------ | ---------------------------------- | ---------------------------- | ---------- | ---------- | --- |
|     |        |        |                               |  ( Y H U W R Q               |            |            |     |
|     |        |        |  7 R W W H Q K D P                 |                         |            |            |     |
|     |        |        |                               |  0 D Q  8 W G               |            |            |     |
|     |        |        |                               |  $ V W R Q  9 L O O D       |            |            |     |
|     |        |        |  , S V Z L F K                     |                         |            |            |     |
|     |        |        |  % U L J K W R Q                   |                         |            |            |     |
|     |        |        |  & K H O V H D                     |                         |            |            |     |
|     |        |        |  0 D Q  & L W \                   |                         |            |            |     |
|     |        |        |                               |  1 H Z F D V W O H           |            |            |     |
|     |        |        |  : H V W  + D P                   |                              |       |            |     |
|     |        |        |  % U H Q W I R U G                 |                         |            |            |     |
|     |        |        |  6 R X W K D P S W R Q             |                         |            |            |     |
|     |        |        |                               |  % R X U Q H P R X W K       |            |            |     |
|     |        |        |  ) X O K D P                       |                         |            |            |     |
|     |        |        |  1 R W W L Q J K D P  ) R U H V W |                         |            |            |     |
|     |        |        |                               |  / L Y H U S R R O           |            |            |     |
|     |        |        |  : R O Y H V                       |                              |       |            |     |
|     |        |        |  / H L F H V W H U                 |                              |            |       |     |
|     |        |        |  $ U V H Q D O                     |                         |            |            |     |
|     |     |     |                                 |                        |         |         |     |
 6 K L I W  L Q     O R J  H [ S H F W H G  V F R U L Q J  W L P H 
Figure3:Marketcalibrationadjustmentstoteamscoringparametersforgameweek25(firstevaluationgameweek,10matches).
Eachpairedrowshowstheshiftfrommodel-estimatedtomarket-calibrated𝜂 forthehome(blue)andaway(orange)team.Posi-
tivevaluesindicatethemarketassignsaslowerscoringratethanthemodel.Rowsorderedbytotalabsoluteshift.
𝜂 =𝜇+𝑎 +𝑑 , we find for each match the calibrated parameters (𝜂𝜅,𝜂𝜅) that minimise
| 𝐴 𝐴 | 𝐻   |           |             |      | 𝐻 𝐴      |     |      |
| --- | --- | --------- | ----------- | ---- | -------- | --- | ---- |
|     |     | ∑︁        | (︀ −𝑝mkt)︀2 | ∑︁(︀ | −𝑝mkt)︀2 |     |      |
|     |     | ℒ=        | 𝑝^          | + 𝑝^ | ,        |     | (13) |
|     |     |           | 𝑜 𝑜         |      | >𝑔 >𝑔    |     |      |
|     |     | 𝑜∈{𝐻,𝐷,𝐴} |             | 𝑔∈𝒢  |          |     |      |
where 𝑝^ 𝑜 and 𝑝^ >𝑔 are simulation-based estimates from the Weibull model at minute 0 evaluated at (𝜂 𝐻 ,𝜂 𝐴 ),
for match outcome 𝑜 and the over-𝑔 goals market, and 𝑝mkt and 𝑝mkt are the corresponding Betfair-implied
|     |     |     |     | 𝑜   | >𝑔  |     |     |
| --- | --- | --- | --- | --- | --- | --- | --- |
probabilities, with 𝒢 ={0.5,1.5,2.5,3.5,4.5}. For minimisation, we use Powell’s method (Powell, 1964), initialised
| at the model-estimated | (𝜂 𝐻 | ,𝜂 𝐴 ). |     |     |     |     |     |
| ---------------------- | ---- | ------- | --- | --- | --- | --- | --- |
In Figure 2, we compare the total-goals distribution from the Weibull model against the market-implied and
empirical rates. The uncalibrated Weibull overestimates the frequency of high-scoring outcomes (five or more
goals), while calibration pulls the distribution close to the Betfair-implied and empirically observed totals.
Figure 3 illustrates the calibration adjustments for Gameweek 25 of the 2024–25 season. Shifts range from
near zero to over 0.47 (a 42-minute increase in Leicester’s expected time to score against Arsenal), reflecting
14

Table4:Pre-matchpredictionperformance(minute0).𝑁 =140matches.Calibratedvariants(·𝜅)arefittedtoBetfairpre-match
| odds;subscript𝜓 | indicatesinclusionofthepost-shotexpectedgoals(PSxG)covariate. |     |         |     |          |        |          |
| --------------- | ------------------------------------------------------------- | --- | ------- | --- | -------- | ------ | -------- |
|                 |                                                               |     | Model   |     | Accuracy | RPS    | Log-loss |
|                 |                                                               |     | Weibull |     | 0.564    | 0.1980 | 0.9560   |
𝜓
|     |     |     | Weibull |     | 0.614 | 0.1829 | 0.9147 |
| --- | --- | --- | ------- | --- | ----- | ------ | ------ |
𝜅,𝜓
|     |     |     | Zou  |     | 0.557 | 0.2041 | 0.9726 |
| --- | --- | --- | ---- | --- | ----- | ------ | ------ |
|     |     |     | Zou𝜅 |     | 0.614 | 0.1824 | 0.9113 |
|     |     |     | Maia | 𝜓   | 0.564 | 0.2036 | 0.9711 |
|     |     |     | Maia |     | 0.614 | 0.1833 | 0.9140 |
𝜅,𝜓
|     |     |     | Betfair |     | 0.614 | 0.1845 | 0.9202 |
| --- | --- | --- | ------- | --- | ----- | ------ | ------ |
the information gap between the model’s scoreline-derived parameters and the market’s richer assessment of
team quality. The predominantly positive direction suggests the uncalibrated model overestimates scoring rates,
| consistent | with the over-prediction |     | of high | goal | counts observed | in  | Figure 2. |
| ---------- | ------------------------ | --- | ------- | ---- | --------------- | --- | --------- |
At minute 0, all three calibrated models (Weibull , Zou , Maia ) closely resemble Betfair (Table 4),
|     |     |     |     |     |     | 𝜅,𝜓 𝜅 | 𝜅,𝜓 |
| --- | --- | --- | --- | --- | --- | ----- | --- |
confirming that the calibration successfully incorporates market information into team-strength parameters across
structurallydifferentmodelclasses,whileretainingeachmodel’sstructureforin-playupdating.Wedonotinterpret
thesesmallRPSandlog-lossadvantagesoverBetfairasarealedge:samplingvariationeasilycoversthedifferences
| at 𝑁 =140,   | and Betfair | would  | likely outperform |     | calibrated | models | at scale. |
| ------------ | ----------- | ------ | ----------------- | --- | ---------- | ------ | --------- |
| 8 Comparison |             | models |                   |     |            |        |           |
For comparison, we select two recent approaches that update scoring intensities during the match: the Bayesian
birth process of Zou etal. (2020) and the Cox process of Maia et al. (2026). We refer to these as the Zou and Maia
models, respectively. We calibrate both models to Betfair Exchange odds at kick-off using the same objective as
the Weibull model (Equation 13), with outcome probabilities computed via a recursive algorithm for the birth
| process   | and Monte Carlo | simulation | for      | the Cox  | process. |     |     |
| --------- | --------------- | ---------- | -------- | -------- | -------- | --- | --- |
| 8.1 Birth | process         | with       | Bayesian | updating |          |     |     |
Zou et al. (2020) build on the non-homogeneous Poisson birth process of Dixon and Robinson (1998), where home
and away goal intensities depend on team-specific attack (𝛼) and defence (𝛽) parameters, score-state multipliers,
and a home advantage factor. Their contribution is a Bayesian update of the composite scoring parameters
𝜃 1 =𝛼 𝐻 𝛽 𝐴 and 𝜃 2 =𝛼 𝐴 𝛽 𝐻 as goals are observed. Using Gamma priors conjugate to the Poisson likelihood, the
15

posterior mean after observing 𝑋(𝑇) home goals by minute 𝑇 is
𝑟 +𝑋(𝑇)
𝜃^ = 1 𝜃^ , (14)
1 01
𝑟 +𝐸 (𝑇)
1 𝐻
where 𝜃^ is the prior estimate from historical matches, 𝐸 (𝑇) is the expected home goals by minute 𝑇, and
01 𝐻
𝑟 =𝐸 (45) balances prior and in-match information: calibrating lightly in the first half and more aggressively in
1 𝐻
the second. Outcome probabilities are computed exactly via a recursive algorithm. Unlike our Weibull model, this
approach updates team strengths through goals alone, without shot-level covariates.
Stoppage time is handled with injury-time multipliers that inflate the scoring rate at minutes 45 and 90,
rather than simulating additional match time. We use this model without covariates: jointly estimating a covariate
coefficient would break the Gamma–Poisson conjugacy underlying the closed-form Bayesian update, while treating
it as a fixed offset would depart from the original specification.
8.2 Cox process with dynamic regressors
Maiaetal.(2026)modelgoalarrivalsasCoxprocesseswithtime-varyingregressors.Homegoalintensityatminute
𝑡 is
(︀ )︀
𝜆 (𝑡)=𝛼 𝛽 exp 𝛿+𝜉 ℎ(𝑡)+𝜉 Δ (𝑡)+𝜉 𝑅 (𝑡) , (15)
𝐻 𝐻 𝐴 half gd 𝐻 rc 𝐻
where𝛿 captureshomeadvantage,ℎ(𝑡)=1if𝑡isinthesecondhalfand0otherwise,Δ (𝑡)and𝑅 (𝑡)arethegoal
𝐻 𝐻
and red-card differences from team 𝐻’s perspective. The model jointly estimates goal, red card, and stoppage time
processes. Red card arrivals follow a non-homogeneous Poisson process with power-law intensity, and stoppage
times for each half are Poisson-distributed with log-linear regressors for red cards and goals scored, with the
second half additionally including a close-match indicator. Outcome probabilities are computed via Monte Carlo
simulation.
The original specification includes a team market value regressor, which we omit due to data limitations.
However, our use of calibration to pre-match odds serves as a reasonable substitute. To control for the addition of
PSxG in our Weibull model, we extend the Cox process intensity with the per-team PSxG deviation covariate
𝑥 (𝑡) defined in Equation 9, applied to home and away intensities with a shared coefficient 𝜉 . This
PSxG,𝑘 psxg
coefficient is estimated jointly with the other parameters and held constant during forward simulation from the
current prediction minute. Both ‘Maia’ variants reported below include this covariate; its marginal effect within
the Cox intensity is limited.
16

| 8.3 Betfair | Exchange |     |     |     |
| ----------- | -------- | --- | --- | --- |
ThemarketbenchmarkusesBetfairExchange1X2last-tradedprices,convertedtoimpliedprobabilitiesbyinverting
the decimal odds and normalising to sum to unity. Since exchange prices at minute 𝑀 may not yet reflect a goal
recorded at minute 𝑀 by the event data provider, we use prices from minute 𝑀 +2. This shift is conservative: a
timing analysis across 470 goals in the 2024–25 training matches shows that 99% of Betfair price reactions are
| absorbed     | within two minutes. |     |     |     |
| ------------ | ------------------- | --- | --- | --- |
| 9 Predictive | performance         |     |     |     |
We denote the base survival model as Weibull, and use Weibull when extended with the post-shot expected
𝜓
goals (PSxG) covariate. A subscript 𝜅 indicates team strengths calibrated to Betfair Exchange at kick-off; thus
Weibull denotes the full model. The same convention applies to the comparison models: Zou , Maia , and
𝜅,𝜓 𝜅 𝜓
| Maia . | Betfair denotes odds-implied | probabilities | from the | 1X2 market. |
| ------ | ---------------------------- | ------------- | -------- | ----------- |
𝜅,𝜓
Table 5 summarises aggregate performance. Weibull 𝜅,𝜓 achieves the highest classification accuracy (70.2%),
close to Betfair (70.6%), though Betfair retains the best RPS and log-loss. When both models incorporate PSxG
and calibration, Maia slightly trails Weibull on RPS (0.130 vs. 0.129) and log-loss (0.696 vs. 0.693), while
|     | 𝜅,𝜓 |     | 𝜅,𝜓 |     |
| --- | --- | --- | --- | --- |
Zou lags substantially despite calibration. This similarity between two structurally different models indicates the
𝜅
| importance | of pre-match calibration | for in-play | forecasting accuracy. |     |
| ---------- | ------------------------ | ----------- | --------------------- | --- |
The closest comparable in-play model is that of Robberechts et al. (2021), who report an aggregate RPS of
0.1338 over a different evaluation window (100 frames per match, five leagues, eight seasons), suggesting that
| Weibull 𝜅,𝜓 | at 0.1294 is competitive | with the state | of the art. |     |
| ----------- | ------------------------ | -------------- | ----------- | --- |
Table5:Aggregatepredictiveperformanceacross140matchesevaluatedateveryminutefromkick-offtofinalwhistle(13,832
predictionpointspermodel).Uncalibratedvariantsusemodel-estimatedteamstrengths;calibratedvariants(·𝜅)arefittedto
Betfairpre-matchodds.Subscript𝜓 indicatesinclusionofthepost-shotexpectedgoals(PSxG)covariate.
|     |     | Model   | Accuracy     | RPS Log-loss |
| --- | --- | ------- | ------------ | ------------ |
|     |     | Weibull | 0.677 0.1353 | 0.7109       |
|     |     | Weibull | 0.682 0.1347 | 0.7091       |
𝜓
|     |     | Weibull 𝜅,𝜓 | 0.702 0.1294 | 0.6933 |
| --- | --- | ----------- | ------------ | ------ |
|     |     | Zou         | 0.661 0.1473 | 0.7844 |
|     |     | Zou𝜅        | 0.682 0.1412 | 0.7569 |
|     |     | Maia        | 0.688 0.1375 | 0.7206 |
𝜓
|     |     | Maia | 0.694 0.1303 | 0.6963 |
| --- | --- | ---- | ------------ | ------ |
𝜅,𝜓
|     |     | Betfair | 0.706 0.1254 | 0.6714 |
| --- | --- | ------- | ------------ | ------ |
17

|     |     |     |     |     |  : H L E X O O  |
| --- | ------ | --- | --- | --- | --------------- |
|     |     |     |     |     |  : H L E X O O, |
 = R X
|     |  V V R O  J R /     |     |     |     |  0 D L D, |
| --- | ----------------------- | --- | --- | --- | --------- |
 % H W I D L U
   
   
   
     
     
 U L D I W H %  V Y  V V R O  J R /       
     
     
     
     
     
|     |    |                  |          |                    |       |
| --- | --- | -------------------- | -------------- | ---------------------- | --------- |
|     |     |  ) L U V W  K D O I |                |  6 H F R Q G  K D O I |           |
Figure4:Left:firsthalf(minutes0–44).Right:secondhalf(minutes45–95).Top:log-lossateachevaluationminute.Bottom:
log-lossdifferencerelativetoBetfair(Δ<0indicatesthemodeloutperformsthemarket).
Figure 4 traces performance by match minute. Both Weibull 𝜅,𝜓 and Maia 𝜅,𝜓 perform close to Betfair. Betfair
holds general dominance throughout the match as the market incorporates information beyond goals and shots
that our covariates do not capture. Betfair’s relative performance improves against all models at minute 45 (the
second-half restart), as the half-time interval allows the market to fully absorb first-half information. Weibull 𝜓
remainsconsistentlyabovethecalibrated version,confirmingtheimportance ofcalibratedteamstrengthestimates.
The log-loss of Zou rises sharply around minute 20, as its Bayesian updating overrides the calibrated pre-match
𝜅
strengths based on sparse goal evidence. In a 0–0 match, the update reduces scoring rates by 30% at minute 20
| and 50% | at half-time, pushing | predictions | heavily toward draws. |     |     |
| ------- | --------------------- | ----------- | --------------------- | --- | --- |
Despite PSxG’s strong in-sample signal, its out-of-sample impact on probabilistic forecasts is small. In the
Maia Cox process, adding PSxG leaves aggregate RPS essentially unchanged (0.1376 without versus 0.1375 with),
and in the Weibull model, the full covariate set yields a similarly modest improvement (0.1353 to 0.1347 RPS).
Calibration to market prices, by contrast, produces the largest reductions across all three architectures. This
suggests that while shot-quality information refines in-sample likelihood, pre-match information dominates the
| accuracy   | gap between models | and the betting | market. |     |     |
| ---------- | ------------------ | --------------- | ------- | --- | --- |
| 10 Betting | simulation         |                 |         |     |     |
Table 6 reports the results of a betting simulation in which each model trades against Betfair in-play 1X2 odds. At
every evaluation minute, the model’s predicted probabilities are compared with the exchange-implied probabilities.
18

Table6:BettingsimulationagainstBetfairin-playodds,140matchesevaluatedeveryminute.Commissionof2%appliedtonet
matchwinnings.
Model Strategy Bets Win(%) NetProfit ROI(%) Sharpe
Weibull Unit 13,455 44 −819.72 −6.1 −6.46
𝜓
Kelly 18,247 39 −24.83 −0.8 −0.93
Weibull Unit 13,455 55 −458.93 −3.4 −4.34
𝜅,𝜓
Kelly 17,458 49 158.15 4.5 5.94
Maia Unit 13,455 50 −1,659.76 −12.3 −15.11
𝜅,𝜓
Kelly 17,077 45 34.65 1.3 1.60
Under unit staking, one unit is placed on the outcome for which the model assigns the highest probability above
the market. Under Kelly staking (Kelly, 1956), every outcome with positive expected value (EV=𝑝·𝑜−1>0) is
stakedattheKellyfraction𝑓 =(𝑏𝑝−𝑞)/𝑏,where𝑝isthemodelprobability,𝑜=1/𝑞 theBetfair-implieddecimal
BF
odds, 𝑏=𝑜−1, and 𝑞=1−𝑝; the bankroll is reset to one unit before each bet, so stakes do not compound.
Weibull is profitable under Kelly staking, achieving an ROI of 4.5% (Sharpe 5.94). At first glance, this
𝜅,𝜓
seems inconsistent with the log-loss of Weibull exceeding Betfair’s at almost all match minutes (Figure 4),
𝜅,𝜓
but profitability and forecast accuracy are not equivalent objectives (see Hubáček and Šír, 2023; Wunderlich and
Memmert, 2020; Wunderlich et al., 2026), since betting returns can arise from exploiting market biases that do
not translate into a measurable accuracy edge. Our finding is consistent with these results and motivates the
profit-based extensions discussed in Section 11. Unit staking is unprofitable (−3.4% ROI): at late-game minutes
where outcomes are near-certain, decimal odds approach 1.0, so a single incorrect unit bet erases dozens of correct
bets that each return only fractions of a unit. Kelly staking avoids this by sizing bets proportional to edge,
reducing exposure when the perceived advantage is small. Weibull is unprofitable under both staking strategies,
𝜓
confirmingthatcalibratedteamstrengthssubstantiallyimprovein-playtradingperformance.Althoughunitstaking
is unprofitable, restricting the strategy to bets with higher expected value proves highly profitable. For example,
EV≥0.20 yields an ROI of 8.5% over 3,241 bets.
While Maia achieves similar predictive accuracy to Weibull (Table 5), it yields markedly lower Kelly
𝜅,𝜓 𝜅,𝜓
returns (1.3% versus 4.5% ROI). This indicates that the strength of Weibull extends beyond accuracy alone,
𝜅,𝜓
and that comparable forecast quality does not necessarily translate into comparable economic value.
Kelly staking shows a broadly upward trajectory of cumulative profit, while unit staking accumulates profit
through the mid-game before late-match bets at short odds erode returns (Figure 5).
Figure 6 is an expected value threshold plot, introduced by Holmes and McHale (2024). For Weibull under
𝜅,𝜓
Kelly staking, ROI rises with the threshold, peaking near 0.2 at over 20% ROI (3,377 bets). Returns decline
19

   
   
   
 
   
   
                                        
 % H W  Q X P E H U
  V W L Q X   / Q 3  H Y L W D O X P X &
 8 Q L W
 . H O O \
Figure5:CumulativeprofitforWeibull againstBetfairin-playodds(𝑁 =140matches),underunitandKellystaking.Commis-
𝜅,𝜓
sionof2%appliedtonetmatchwinnings.
  
  
  
  
 
 
                                            
 ( 9  W K U H V K R O G
     , 2 5
  
                         
  
  
  
 
 
                                            
 ( 9  W K U H V K R O G
(A)Unitstaking
     , 2 5
                         
(B)Kellystaking
Figure6:ROIatdifferentexpectedvalue(EV)thresholds.Greynumbersindicatebetcounts.PositiveROIpersistsacrossarange
ofthresholds,indicatingtheedgeisnotconfinedtomarginalbets.
past this point, perhaps reflecting the winner’s curse (Capen et al., 1971): at seemingly large edges, the filter
disproportionately selects bets where the model’s probability, rather than the market’s, is furthest from the truth.
A potential concern is that the model’s edge is derived from an information timing advantage: the model
observesagoalandupdatesimmediately,whereasexchangepricesmaylagbyoneortwominutes.WeclassifyKelly
bets into those placed in a “goal window”—evaluation points where a goal occurred in the preceding five-minute
interval—and those outside it. Of the 17,458 Kelly bets, 3,212 fall in goal windows (gross ROI 4.7%) and 14,246
outside them (gross ROI 4.9%). The similar profitability across both settings indicates that the model’s edge does
not arise from exploiting stale post-goal prices. The 140-match sample is, however, small for betting evaluation,
where ROI and Sharpe are sensitive to outliers; we interpret these figures as preliminary.
20

11 Conclusion
We have extended the Weibull accelerated failure time model of Leriou and Ntzoufras (2025) for in-play football
forecasting, incorporating half-specific hazard parameters, post-shot expected goals as a time-varying covariate,
and a novel calibration approach that aligns team strength parameters to Betfair Exchange prices at kick-off. The
calibrated Weibull model exhibits a similar classification accuracy to Betfair across 140 evaluation matches, while
retaininginterpretableteam-levelparametersandcovariateeffectsthatthemarketdoesnotprovide.Acomparison
with the Bayesian birth process of Zou et al. (2020) and the Cox process of Maia et al. (2026), both calibrated
to the same pre-match odds, confirms that calibration to market prices is the dominant driver of predictive
accuracy. These findings support the view of Forrest et al. (2005) and Wunderlich (2025) that betting odds encode
information difficult to replicate from historical match data, and suggest that integrating market prices into goal
arrival models is a productive direction for in-play forecasting. The profitable betting results provide preliminary
evidence that in-play exchange prices do not fully incorporate shot-level information between scoring events.
Our evaluation relies on Betfair’s last-traded prices, which approximate the available odds but may not reflect
executable prices at the time of prediction. This, combined with the use of three distinct data sources (WhoScored,
FBref, Betfair) whose event timestamps do not always align, means the betting simulation results should be
interpretedwith caution.The140-matchsampleisalso smallforbettingevaluation, whereROIandSharpefigures
aresensitivetooutliersandsamplingvariance.WunderlichandMemmert(2020)demonstratethatpositivebetting
returns can arise without a superior forecasting model, and that accuracy and profitability are distinct objectives.
For this reason, we consider the predictive accuracy results more robust than the betting returns, and believe that
methodical replication is needed to validate profitability claims in sports forecasting (Clegg and Cartlidge, 2025).
Furthermore, PSxG values were sourced from FBref, which has since lost access to the underlying Opta statistics.3
Future research could extend the model in several directions. The market’s consistent advantage from minute
20 onwards, and particularly at the second-half restart, suggests the model would benefit from stronger in-play
covariates.Substitutionsareanaturalcandidate:managersusethemtoalterteamshapeandattackingintent,and
theyareeasilyobserved.Expectedthreatfrompassingsequences(Singh,2019)couldcapturesustainedmomentum
more effectively than shot-level statistics, which are still relatively sparse by nature. The half-time gap could also
be narrowed by incorporating half-time market prices as a second calibration point, updating team strengths
mid-match in the same way we calibrate to pre-match odds.
3 https://www.sports-reference.com/blog/2026/01/fbref-stathead-data-update/
21

Our evaluation is limited to 140 English Premier League matches from a single half-season. Extending to
multipleleaguesandseasonswouldtestthegeneralisabilityofboththeunderlyingWeibullmodelandthecalibration
approach, particularly in leagues where second-half scoring patterns or market liquidity may differ. Given that the
calibration method itself is not specific to the Weibull model and could be applied to any intensity-based goal
arrival process, a deeper evaluation across model classes would clarify which model choice is most suitable. Access
to Betfair’s Pro tier historical data, which records limit order book depth at 50ms intervals, would further enable
executable rather than last-traded prices, supporting a more rigorous test of betting profitability.
A final direction is to optimise the model directly for profitability rather than for likelihood. Wunderlich
et al. (2026) show theoretically that the equivalence of accuracy- and profitability-optimal model selection rests on
restrictive assumptions, and Hubáček and Šír (2023) demonstrate in NBA betting that an accuracy-inferior model
can produce systematic profits when decorrelating predictions from market prices is included in the optimisation
function. While our calibration step targets pre-match market consistency, team-strength estimation could instead
target profit, fitting parameters that maximise expected returns against historical in-play prices rather than
market-fit at kick-off. We make our code available at [X].
Funding: LC’s PhD is supported by a studentship from the Engineering and Physical Sciences Research Council
(EPSRC) Doctoral Training Partnership (DTP), grant number EP/W524414/1. JC is supported by the UK
Research and Innovation (UKRI) Engineering and Physical Sciences Research Council (EPSRC), grant number
EP/Y028392/1: AI for Collective Intelligence (AI4CI). ZS received no specific funding for this work.
References
G.Ayana,A.Ehlert,J.Ehlert,L.Santagata,M.Torricelli,andB.Klein. Temporaldynamicsofgoalscoringinsoccer,2025. arXiv
preprintarXiv:2501.18606.https://arxiv.org/abs/2501.18606.
G.Boshnakov,T.Kharrat,andI.G.McHale. AbivariateWeibullcountmodelforforecastingassociationfootballscores. Interna-
tionalJournalofForecasting,33(2):458–466,2017. doi:10.1016/j.ijforecast.2016.11.006.
R.Bunker,C.Yeung,andK.Fujii. Machinelearningforsoccermatchresultprediction. InArtificialIntelligence,Optimization,and
DataSciencesinSports,pages7–49.Springer,2024. doi:10.1007/978-3-031-76047-1_2.
E.C.Capen,R.V.Clapp,andW.M.Campbell. Competitivebiddinginhigh-risksituations. JournalofPetroleumTechnology,23
(06):641–653,1971. doi:10.2118/2993-PA.
22

L.CleggandJ.Cartlidge. Notfeelingthebuzz:Correctionstudyofmispricingandinefficiencyinonlinesportsbooks. International
JournalofForecasting,41(2):798–802,2025. doi:10.1016/j.ijforecast.2024.06.012.
A.C.ConstantinouandN.E.Fenton. Solvingtheproblemofinadequatescoringrulesforassessingprobabilisticfootballforecast
models. JournalofQuantitativeAnalysisinSports,8(1):1–14,2012. doi:10.1515/1559-0410.1418.
M.DixonandM.Robinson. Abirthprocessmodelforassociationfootballmatches. JournaloftheRoyalStatisticalSociety:Series
D(TheStatistician),47(3):523–538,1998. URLhttp://www.jstor.org/stable/2988632.
M.J.DixonandS.G.Coles. Modellingassociationfootballscoresandinefficienciesinthefootballbettingmarket. Journalofthe
RoyalStatisticalSociety:SeriesC(AppliedStatistics),46(2):265–280,1997. doi:10.1111/1467-9876.00065.
L.Egidi,F.Pauli,andN.Torelli. Combininghistoricaldataandbookmakers’oddsinmodellingfootballscores. StatisticalModelling,
18(5-6):436–459,2018. doi:10.1177/1471082X18798414.
E.S.Epstein. Ascoringsystemforprobabilityforecastsofrankedcategories. JournalofAppliedMeteorology(1962-1982),8(6):
985–987,1969. doi:10.1175/1520-0450(1969)008<0985:ASSFPF>2.0.CO;2.
D.Forrest,J.Goddard,andR.Simmons. Odds-settersasforecasters:ThecaseofEnglishfootball. InternationalJournalof
Forecasting,21(3):551–564,2005. doi:10.1016/j.ijforecast.2005.03.003.
B.HolmesandI.G.McHale. Forecastingfootballmatchresultsusingaplayerratingbasedmodel. InternationalJournalof
Forecasting,40(1):302–312,2024. doi:10.1016/j.ijforecast.2023.03.002.
O.HubáčekandG.Šír. Beatingthemarketwithabadpredictivemodel. InternationalJournalofForecasting,39(2):691–719,2023.
doi:10.1016/j.ijforecast.2022.02.001.
J.D.KalbfleischandR.L.Prentice. TheStatisticalAnalysisofFailureTimeData. JohnWiley&Sons,Hoboken,NJ,2ndedition,
2011.
D.KarlisandI.Ntzoufras. AnalysisofsportsdatabyusingbivariatePoissonmodels. JournaloftheRoyalStatisticalSociety:Series
D(TheStatistician),52(3):381–393,2003. doi:10.1111/1467-9884.00366.
J.L.Kelly. Anewinterpretationofinformationrate. TheBellSystemTechnicalJournal,35(4):917–926,1956. doi:10.1002/j.1538-
7305.1956.tb03809.x.
F.J.KlaassenandJ.R.Magnus. Forecastingthewinnerofatennismatch. EuropeanJournalofOperationalResearch,148(2):
257–267,2003. doi:10.1016/S0377-2217(02)00682-3.
D.G.KleinbaumandM.Klein. SurvivalAnalysis:ASelf-LearningText. Springer,3rdedition,2012. doi:10.1007/978-1-4419-6646-9.
M.Klemp,F.Wunderlich,andD.Memmert. In-playforecastinginfootballusingeventandpositionaldata. ScientificReports,11
(1):24139,2021. doi:10.1038/s41598-021-03157-3.
S.KovalchikandM.Reid. Acalibrationmethodwithdynamicupdatesforwithin-matchforecastingofwinsintennis. International
JournalofForecasting,35(2):756–766,2019. doi:10.1016/j.ijforecast.2017.11.008.
I.LeriouandI.Ntzoufras. SurvivalmodelingofgoalarrivaltimesinEnglishPremierLeague. ComputationalStatistics,40(4):
2109–2133,2025. doi:10.1007/s00180-024-01589-9.
M.J.Maher. Modellingassociationfootballscores. StatisticaNeerlandica,36(3):109–118,1982. doi:10.1111/j.1467-
9574.1982.tb00782.x.
23

L.F.G.N.Maia,T.Pennanen,M.A.H.B.daSilva,andR.S.Targino. Stochasticmodellingoffootballmatchesusingdynamic
regressors. InternationalJournalofForecasting,42(2):181–202,2026. doi:10.1016/j.ijforecast.2025.10.006.
| M.J.Moroney. | FactsfromFigures. | Penguin,London,3rdedition,1956. |
| ------------ | ----------------- | ------------------------------- |
R.PollardandC.Reep. Measuringtheeffectivenessofplayingstrategiesatsoccer. JournaloftheRoyalStatisticalSocietySeries
| D:TheStatistician,46(4):541–550,1997. |     | doi:10.1111/1467-9884.00108. |
| ------------------------------------- | --- | ---------------------------- |
M.J.Powell. Anefficientmethodforfindingtheminimumofafunctionofseveralvariableswithoutcalculatingderivatives. The
| ComputerJournal,7(2):155–162,1964. |     | doi:10.1093/comjnl/7.2.155. |
| ---------------------------------- | --- | --------------------------- |
C.ReepandB.Benjamin. Skillandchanceinassociationfootball. JournaloftheRoyalStatisticalSociety.SeriesA(General),131
| (4):581–585,1968. | doi:10.2307/2343726. |     |
| ----------------- | -------------------- | --- |
P.Robberechts,J.VanHaaren,andJ.Davis. ABayesianapproachtoin-gamewinprobabilityinsoccer. InProceedingsofthe27th
ACMSIGKDDConferenceonKnowledgeDiscovery&DataMining,pages3512–3521,2021. doi:10.1145/3447548.3467194.
R.M.SilvaandT.B.Swartz. Analysisofsubstitutiontimesinsoccer. JournalofQuantitativeAnalysisinSports,12(3):113–122,
| 2016. | doi:10.1515/jqas-2015-0114. |     |
| ----- | --------------------------- | --- |
K.Singh. IntroducingExpectedThreat(xT),2019. URLhttps://karun.in/blog/expected-threat.html. Accessed:2026-05-15.
E.ŠtrumbeljandM.Robnik-Šikonja. Onlinebookmakers’oddsasforecasts:ThecaseofEuropeansoccerleagues. International
JournalofForecasting,26(3):482–488,2010. doi:10.1016/j.ijforecast.2009.10.005.
E.ŠtrumbeljandP.Vračar. SimulatingabasketballmatchwithahomogeneousMarkovmodelandforecastingtheoutcome.
InternationalJournalofForecasting,28(2):532–542,2012. doi:10.1016/j.ijforecast.2011.01.004.
A.Titman,D.Costain,P.Ridall,andK.Gregory. Jointmodellingofgoalsandbookingsinassociationfootball. JournaloftheRoyal
StatisticalSocietySeriesA:StatisticsinSociety,178(3):659–683,2015. doi:10.1111/rssa.12075.
P.Volf. Arandompointprocessmodelforthescoreinsportmatches. IMAJournalofManagementMathematics,20(2):121–131,
| 2009. | doi:10.1093/imaman/dpn027. |     |
| ----- | -------------------------- | --- |
N.M.Watanabe,P.Wicker,andJ.C.Reuter. DeterminantsofstoppagetimeawardedtoteamsintheEnglishPremierLeague.
InternationalJournalofSportFinance,10(4):310–327,2015. doi:10.1177/155862351501000402.
E.Wheatcroft. Evaluatingprobabilisticforecastsoffootballmatches:thecaseagainsttherankedprobabilityscore. Journalof
QuantitativeAnalysisinSports,17(4):273–287,2021. doi:10.1515/jqas-2019-0089.
J.WolfersandE.Zitzewitz. Predictionmarkets. JournalofEconomicPerspectives,18(2):107–126,2004. doi:
10.1257/0895330041371321.
F.Wunderlich. Usingthewisdomofcrowdsinsports:howperformanceanalysisinfootballcanbenefitfromtheinforma-
tionenclosedinbettingodds. InternationalJournalofPerformanceAnalysisinSport,25(4):687–706,2025. doi:
10.1080/24748668.2024.2439034.
F.WunderlichandD.Memmert. Arebettingreturnsausefulmeasureofaccuracyin(sports)forecasting? InternationalJournalof
| Forecasting,36(2):713–722,2020. |     | doi:10.1016/j.ijforecast.2019.08.009. |
| ------------------------------- | --- | ------------------------------------- |
F.Wunderlich,M.G.Caparrós,andD.Memmert. Doestheconsiderationofmarketpricesinmodelselectionincreasemodel
profitability?Evidencefromtheory,artificialdataandreal-worlddata. InternationalJournalofForecasting,2026. doi:
| 10.1016/j.ijforecast.2025.11.006. |     | Inpress,correctedproof. |
| --------------------------------- | --- | ----------------------- |
24

Q.Zou,K.Song,andJ.Shi. ABayesianin-playpredictionmodelforassociationfootballoutcomes. AppliedSciences,10(8):2904,
2020. doi:10.3390/app10082904.
25
