JournalTitle
Forecast Sports Outcomes under XX(X):1–13
©TheAuthor(s)0000
Reprintsandpermission:
Efficient Market Hypothesis: Theoretical
sagepub.co.uk/journalsPermissions.nav
DOI:10.1177/ToBeAssigned
and Experimental Analysis of Odds-Only www.sagepub.com/
SAGE
and Generalised Linear Models
Kaito Goto1, Naoya Takeishi1 and Takehisa Yairi1
Keywords
PredictiveModelling,ForecastGameOutcomes,SportsForecasting
Abstract challengingbecausemanyfactors,suchashomeadvantage,
player quality, team chemistry, and others, can influence
Convertingbettingoddsintoaccurateoutcomeprobabilities
sportsoutcomesConstantinouandFenton(2017).
is a fundamental challenge in order to use betting odds as
In sports betting markets, bookmakers set betting odds
a benchmark for sports forecasting and market efficiency
that are high enough to attract bettors but low enough to
analysis.Inthisstudy,weproposetwomethodstoovercome
be profitable. Rational bettors then attempt to find betting
the limitations of existing conversion methods. Firstly, we
odds that are set above fair odds to generate a long-
propose an odds-only method to convert betting odds to
term profit. Under the Efficient Market Hypothesis (EMH)
probabilities without using historical data for model fitting.
Malkiel (1989), all relevant information about a sports
While existing odds-only methods, such as Multiplicative,
outcome is assumed to be reflected in the betting odds.
Shin, and Power exist, they do not adjust for biases
Consequently,under EMH,bettorscannotfind bettingodds
or relationships we found in our betting odds dataset,
thataresetabovefairoddstosecurealong-termprofit.This
which consists of 90014 football matches across five
enables economic research on market efficiency Angelini
different bookmakers. To overcome these limitations, our
and De Angelis (2019) and portfolio management Huba´cˇek
proposed Odds-Only-Equal-Profitability-Confidence (OO-
etal.(2019)tobeconductedusingbettingodds.
EPC)methodalignswiththebookmakers’pricingobjectives
Sports professionals and researchers often use betting
ofhavingequalconfidenceinprofitabilityforeachoutcome.
odds under the EMH to account for the many factors
Weprovideempiricalevidencefromourbettingoddsdataset
that influence sports outcomes. Betting odds have been
that, for the majority of bookmakers, our proposed OO-
showntocorrelatemorestronglywithactualoutcomesthan
EPC method outperforms the existing odds-only methods.
officialrankings.Forexample,Leitneretal.(2010)showed
Beyond controlled experiments, we applied the OO-EPC
that odds-based predictions outperformed FIFA rankings
method under real-world uncertainty by using it for six
when forecasting the results of the Euro 2008 football
iterations of an annual basketball outcome forecasting
tournament. As a result, betting odds are often used as a
competition. Secondly, we propose a generalised linear
benchmark to evaluate the accuracy of sports forecasting
modelthatutiliseshistoricaldatafor modelfittingandthen
models McHale and Morton (2011), or to propose models
converts betting odds to probabilities. Existing generalised
that attempt to capture inefficiencies in betting markets
linear models attempt to capture relationships that the
da Costa et al. (2022). In addition, betting odds can be
Efficient Market Hypothesis already captures. To overcome
used to calculate Elo ratings Elo (1967) to measure the
this shortcoming, our proposed Favourite-Longshot-Bias-
strengthoffootballteamsWunderlichandMemmert(2018).
Adjusted Generalised Linear Model (FL-GLM) fits just
Such odds-derived Elo ratings can help sports organisers
one parameter to capture the favourite-longshot bias,
develop fairer tournament structures and ranking systems.
providing a more interpretable alternative. We provide
However, relatively few studies have focused on converting
empirical evidence from historical football matches where,
betting odds to probabilities, even though this conversion
forallbookmakers,ourproposedFL-GLMoutperformsthe
is important for using betting odds as a benchmark and for
existingmultinomialandlogisticgeneralisedlinearmodels.
accuratelyestimatingtheprobabilitiesofsportsoutcomes.
Introduction
1ResearchCenterforAdvancedScienceandTechnology,TheUniversity
Professional sport is a growing industry Bayarslan (2023), ofTokyo,Japan
which increases the availability of betting odds datasets for
Correspondingauthor:
analysing market efficiencies and biases in betting odds
KaitoGoto,ResearchCenterforAdvancedScienceandTechnology,The
markets to estimate the probability of sports outcomes. UniversityofTokyo,153-8904,Komaba4-6-1,Meguro-kuTokyo,Japan
However, estimating the probability of sports outcomes is Email:kaitogoto@g.ecc.u-tokyo.ac.jp
Preparedusingsagej.cls[Version:2017/01/17v1.20]
6202
rpA
91
]LM.tats[
1v49171.4062:viXra

| 2   |     |     |     |     |     |     |     |     |     |     | JournalTitleXX(X) |     |     |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | ----------------- | --- | --- |
Four notable methods currently convert betting odds to counterparts, because the fitted parameter can be used to
probabilitieswithoutusinghistoricaldata.Themultiplicative measure the amount of favourite-longshot bias that exists
conversionChernovandVovk(2009),twovariantsofShin’s forthegivensetofhistoricalbettingodds.Furthermore,we
Sˇtrumbelj
conversion (2014); Kizildemir et al. (2025), and prove that multiplicative conversion and power conversion
thepowerconversionClarkeetal.(2017).Themostcommon areequivalenttoourproposedFL-GLMwhentheparameter
approachisthemultiplicativeconversionChernovandVovk achieves a specific condition; we used this property to test
(2009), which normalises the inverse odds to estimate theassumptionsmadebytheseexistingodds-onlymethods.
the outcome probabilities. However, this method assumes We perform experiments on historical data using betting
that bettors have the same expected loss on all outcomes. odds for 90,014 football matches across five different
This assumption contradicts the favourite-longshot bias bookmakers from the 2012 to 2024 seasons Buchdahl
Griffith(1949),whichindicatesthatoutcomeswithahigher (2024),whichprovidedalargedatasetforevaluation.Using
probability of winning tend to have a lower expected loss this historical dataset, we evaluate the accuracy of the
forbettors.Infinancialmarkets,thisbiasimpliesthatin-the- probabilities computed by the odds-only methods and the
moneyoptionshavehigherexpectedreturnsthanout-of-the- generalised linear models, and we also measure the draw
moneyoptionsHodgesetal.(2003). bias, where we observed that the favourite-longshot bias is
lesspronouncedfordrawoutcomesthandecisiveoutcomes.
| Shin’s | conversion | has | two variants. |     | A numerical | variant |     |     |     |     |     |     |     |
| ------ | ---------- | --- | ------------- | --- | ----------- | ------- | --- | --- | --- | --- | --- | --- | --- |
Sˇtrumbelj
(2014) that assumes insider bettors exist only for In addition to the experiments, predictive competitions
thesuccessfuloutcome,andananalyticalvariantKizildemir allowustoexaminehowmethodsperformunderreal-world
et al. (2025) that allows insider bettors to exist for any uncertainty. We have made our proposed OO-EPC method
outcome. We provide novel propositions to prove that both available as an open-source repository, which has been
publiclyacknowledgedbymorethan10goldmedal-winning
variantsassumethatastheproportionofinsiderbettorsinthe
marketdecreases,thebettingoddsapproachfairodds.Under and more than 100 medal-winning solutions. The author
this assumption, a betting market with a smaller sum of has applied it to his solution for the predictive modelling
inverseodds(booksum),whichhasoddsclosertofairodds, competition, and we provide an informal analysis of his
| shouldhavelessaccuratebettingoddsbecausefewerinsiders |     |     |     |     |     |     | results. |     |     |     |     |     |     |
| ----------------------------------------------------- | --- | --- | --- | --- | --- | --- | -------- | --- | --- | --- | --- | --- | --- |
participate to lower the betting odds for the successful Our two novel methods both convert betting odds to
outcome. However, we did not find a significant correlation probabilities,butunderdifferentdataavailabilitysituations.
between the booksum of a market and the accuracy of its The proposed OO-EPC method estimates the outcome
bettingodds. probabilities directly from the betting odds, without relying
The power method raises all inverse odds to the same on historical data, whereas the proposed FL-GLM uses
|          |       |        |        |        |         |             | historical | data for | model | fitting | and then | converts | betting |
| -------- | ----- | ------ | ------ | ------ | ------- | ----------- | ---------- | -------- | ----- | ------- | -------- | -------- | ------- |
| constant | power | Clarke | et al. | (2017) | so that | the implied |            |          |       |         |          |          |         |
probabilities sum to the number of successful outcomes. oddstoprobabilities.
ThisassumesapowerlawrelationshipClausetetal.(2009)
| between        | inverse | odds and | probabilities, |               | with | no intercept     |         |       |     |     |     |     |     |
| -------------- | ------- | -------- | -------------- | ------------- | ---- | ---------------- | ------- | ----- | --- | --- | --- | --- | --- |
|                |         |          |                |               |      |                  | Related | Works |     |     |     |     |     |
| term. However, |         | we found | that           | the intercept |      | is statistically |         |       |     |     |     |     |     |
Existingmethodsforconvertingbettingoddstoprobabilities
significant,whichcontradictsthisassumption.
We propose a novel odds-only method that assumes the can be divided into two groups: odds-only methods and
generalisedlinearmodels.
amountofindependentbetsplacedonanoutcomeislinearly
| related to | the inverse | odds. | We  | provide | novel | propositions |     |     |     |     |     |     |     |
| ---------- | ----------- | ----- | --- | ------- | ----- | ------------ | --- | --- | --- | --- | --- | --- | --- |
that this assumption aligns with the bookmaker’s objective Odds-Only Methods
| of generating | the | same | profit | regardless | of  | the outcome. |           |         |         |         |      |                  |     |
| ------------- | --- | ---- | ------ | ---------- | --- | ------------ | --------- | ------- | ------- | ------- | ---- | ---------------- | --- |
|               |     |      |        |            |     |              | Odds-only | methods | convert | betting | odds | to probabilities |     |
WefoundempiricalevidencethatourproposedOdds-Only-
|     |     |     |     |     |     |     | without using | any | historical | data | for model | fitting. | This |
| --- | --- | --- | --- | --- | --- | --- | ------------- | --- | ---------- | ---- | --------- | -------- | ---- |
Equal-Profitability-Confidence (OO-EPC) method outper- group includes the multiplicative method Chernov and
formsallexistingodds-onlymethods.Wealsoprovidenovel
|     |     |     |     |     |     |     | Vovk (2009), | Shin | conversion’s |     | numerical | and analytical |     |
| --- | --- | --- | --- | --- | --- | --- | ------------ | ---- | ------------ | --- | --------- | -------------- | --- |
propositionsandexperimentalevidencethatotherodds-only
|         |            |             |      |         |            |           | variants Sˇtrumbelj |        | (2014); | Kizildemir     | et    | al. (2025), | and |
| ------- | ---------- | ----------- | ---- | ------- | ---------- | --------- | ------------------- | ------ | ------- | -------------- | ----- | ----------- | --- |
| methods | rely on    | assumptions |      | with no | supportive | evidence, |                     |        |         |                |       |             |     |
|         |            |             |      |         |            |           | the power           | method | Clarke  | et al. (2017). | These | methods     | are |
| whereas | our method | aligns      | with | how     | bookmakers | set the   |                     |        |         |                |       |             |     |
computationallyefficientbecausetheydonotrequiremodel
bettingodds.
fitting,butaretypicallylessaccurate,sincetheydonotutilise
| On the | other | hand, | generalised |     | linear models | utilise |     |     |     |     |     |     |     |
| ------ | ----- | ----- | ----------- | --- | ------------- | ------- | --- | --- | --- | --- | --- | --- | --- |
historicaldata.
| historical | betting | odds | for model | fitting | and | then convert |     |     |     |     |     |     |     |
| ---------- | ------- | ---- | --------- | ------- | --- | ------------ | --- | --- | --- | --- | --- | --- | --- |
bettingoddstoprobabilities.WeproposeanovelFavourite- Multiplicative Conversion Multiplicative conversion Cher-
Longshot-Bias-Adjusted Generalised Linear Model (FL- nov and Vovk (2009) converts betting odds to probabilities
GLM)thatfitsapowerlawrelationshipbetweentheinverse without using any parameters by normalising the inverse
odds and probabilities, but with an adaptive intercept to odds. But this simplicity relies on a naive assumption that
ensure the probabilities sum to the number of successful the expected loss for bettors is the same for all outcomes.
outcomes. Our proposed FL-GLM converts betting odds Themultiplicativeconversionisananalyticalsolutionthatis
to probabilities more accurately than other existing definedinAlgorithm1.
counterparts, which are multinomial logistic regression The multiplicative conversion assumes the expected loss
Baxter (1990) and ordered logistic regression McCullagh for all outcomes are equal and can be expressed as (1− t)
s
(1980).Also,ourproposedFL-GLMfitsjustoneparameter, where t and s denote the number of successful outcomes
making it significantly more interpretable than its existing andthebooksum,respectively.However,thisisasignificant
Preparedusingsagej.cls

| RELATEDWORKS |     |     |     |     |     |     |     |     |     |     |     |     |     |     | 3   |
| ------------ | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
Algorithm1:MultiplicativeConversion Algorithm2:NumericalvariantofShinConversion
Input:Numberofpossibleoutcomesdenotedbyk; Input:Numberofpossibleoutcomesdenotedbyk;
| 1   |     |     |     |     |     |     |     | 1   |     |     |     |     |     |     |     |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
Inputvectorofbettingoddsdenotedby Inputvectorofbettingoddsdenotedby
x=[x ,x ,...,x ];Numberofsuccessfuloutcomes x=[x ,x ,...,x ];Convergencethresholddenoted
|            | 1 2 | k   |     |     |     |     |     |        | 1 2                                  | k   |     |     |     |     |     |
| ---------- | --- | --- | --- | --- | --- | --- | --- | ------ | ------------------------------------ | --- | --- | --- | --- | --- | --- |
| denotedbyt |     |     |     |     |     |     |     | byδisδ | =10−12forourexperiments;Proportionof |     |     |     |     |     |     |
2 Output:Outputvectorofimpliedprobabilities insiderbettorsforpreviousandcurrentiterationis
denotedbyyˆ=[yˆ ,yˆ ,...,yˆ ] denotedbyz andz respectively;Numberof
|     |     |     | 1 2 | k   |     |     |     |     |     | α   | β   |     |     |     |     |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
Getthevectorofinverseoddsdenotedby successfuloutcomesdenotedbyt
3
x−1 =[x−1,x−1,...,x−1]. 2 Output:Outputvectorofimpliedprobabilities
|           | 1            | 2           | k          |         |          |        |     |             |            |             |                 |              |     |     |     |
| --------- | ------------ | ----------- | ---------- | ------- | -------- | ------ | --- | ----------- | ---------- | ----------- | --------------- | ------------ | --- | --- | --- |
|           |              |             |            |         | (cid:80) | k −    | 1   | d e n o     | t ed b y   | yˆ = [ yˆ   | , yˆ , .. . ,   | yˆ ]         |     |     |     |
| 4 C o m p | u t e b o o  | k s u m     | d e n o te | d b y s | = 1      | x      |     |             |            |             | 1 2             | k            |     |     |     |
|           |              |             |            |         | t        | i= 1 i |     |             |            |             |                 |              |     |     |     |
|           |              |             |            |         |          | − 1    |     | 3 G e t t h | e v e c to | r o f i n v | e r s e o d d   | s d enotedby |     |     |     |
| 5 N o rm  | a l i se p r | o b a b ili | ti e s d e | no t ed | b yyˆ =  | x      |     |             |            |             |                 |              |     |     |     |
|           |              |             |            |         |          | s      |     | x − 1       | = [ x −    | 1 , x − 1 , | . . . , x − 1 ] |              |     |     |     |
| returnyˆ  |              |             |            |         |          |        |     |             | 1          | 2           | k               |              |     |     |     |
6
4 z α =0.Noticeweinitiallyassumenobettorshave
insideinformation
z =1/δ
5 β
drawback because we cannot assume the expected loss for Computebooksumdenotedbys= (cid:80)k x− 1
|     |     |     |     |     |     |     |     | 6   |     |     |     |     | i=1 i |     |     |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | ----- | --- | --- |
alloutcomestobeequal,becausethefavourite-longshotbias
|                                                         |     |     |     |     |     |     |     | 7 while|z | α −z | β |>δdo   |     |     |     |     |     |
| ------------------------------------------------------- | --- | --- | --- | --- | --- | --- | --- | --------- | ---- | --------- | --- | --- | --- | --- | --- |
| Griffith(1949)impliesthattheexpectedlossforbettorstends |     |     |     |     |     |     |     | z         | ←z   |           |     |     |     |     |     |
|                                                         |     |     |     |     |     |     |     | 8 α       | β    |           |     |     |     |     |     |
| tobesmallerforoutcomesthathaveahigherprobabilityof      |     |     |     |     |     |     |     |           |      | (cid:114) |     |     |     |     |     |
x− 2
|          |     |     |     |     |     |     |     |        | (cid:80)k | z 2+  | 4 (1 −zα) | i −2 |     |     |     |
| -------- | --- | --- | --- | --- | --- | --- | --- | ------ | --------- | ----- | --------- | ---- | --- | --- | --- |
| winning. |     |     |     |     |     |     |     | 9 z    | ←         | i=1 α |           | s    |     |     |     |
|          |     |     |     |     |     |     |     | β      |           |       | n − 2     |      |     |     |     |
|          |     |     |     |     |     |     |     | 10 end |           |       |           |      |     |     |     |
S h i n C o n v e r si o n S h in co n v e rs io n co n v e rt s b e tt in g o d d s to (cid:113) x− 2−zβ
|     |     |     |     |     |     |     |     |        | z 2+4( | 1 − zβ ) |     |     |     |     |     |
| --- | --- | --- | --- | --- | --- | --- | --- | ------ | ------ | -------- | --- | --- | --- | --- | --- |
|     |     |     |     |     |     |     |     | 11 yˆ= | β      |          | s   |     |     |     |     |
pr o b a bi li ti e s w i t hou t u sin g a n y p ar am e t er s b y c o m p ut i n g th e 2 ( 1− zβ )
| optimal | proportion | of  | insider | bettors, | denoted |     | by z , for | 12 returnyˆ |     |     |     |     |     |     |     |
| ------- | ---------- | --- | ------- | -------- | ------- | --- | ---------- | ----------- | --- | --- | --- | --- | --- | --- | --- |
α
thebookmaker’sprofitmaximisationunderthegivenbetting
| odds. There | are | two | variants | of the | Shin | conversion. | The |     |     |     |     |     |     |     |     |
| ----------- | --- | --- | -------- | ------ | ---- | ----------- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
Algorithm3:AnalyticalvariantofShinConversion
| numerical | variant | of the | Shin | conversion |     | Sˇtrumbelj | (2014) |     |     |     |     |     |     |     |     |
| --------- | ------- | ------ | ---- | ---------- | --- | ---------- | ------ | --- | --- | --- | --- | --- | --- | --- | --- |
assumes that there exists insider bettors for the successful Input:Numberofpossibleoutcomesdenotedbyk;
1
outcome only and converts betting odds to probabilities Inputvectorofbettingoddsdenotedby
numerically. Whereas Kizildemir et al. (2025) is a more x=[x ,x ,...,x ];Proportionofinsiderbettorsfor
1 2 k
efficient variant of the Shin conversion because it converts outcomeidenotedbyz i ;Numberofsuccessful
betting odds to probabilities analytically and assumes that outcomesdenotedbyt
therecanexistinsiderbettorsformanyoutcomes. Output:Outputvectorofimpliedprobabilities
2
Numerical variant of Shin conversion is defined in denotedbyyˆ=[yˆ ,yˆ ,...,yˆ ]
|     |     |     |     |     |     |     |     |     |     |     | 1 2 | k   |     |     |     |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
Getthevectorofinverseoddsdenotedby
| Algorithm2.AnalyticalvariantofShinconversionisdefined |     |     |     |     |     |     |     | 3   |     |     |     |     |     |     |     |
| ----------------------------------------------------- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
=[x−1,x−1,...,x−1]
| inAlgorithm3. |     |     |     |     |     |     |     | x−1 |     |     |     |           |     |     |     |
| ------------- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --------- | --- | --- | --- |
|               |     |     |     |     |     |     |     |     | 1   | 2   | k   |           |     |     |     |
|               |     |     |     |     |     |     |     |     |     |     |     | (cid:80)k | x−  | 1   |     |
Both variants assume that as the proportion of insiders 4 Computebooksumdenotedbys=
|     |     |     |     |     |     |     |     |     |     |     |     |     | i=1 i |     |     |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | ----- | --- | --- |
decreases, the betting odds approach fair odds, as proven 5 Computecomplementvectordenotedby
=x−1−(s−x−1)
| by the novel | propositions |     | we  | provide | in  | Proposition | 1 and | c i |     |     |     |     |     |     |     |
| ------------ | ------------ | --- | --- | ------- | --- | ----------- | ----- | --- | --- | --- | --- | --- | --- | --- | --- |
i i
Proposition2.Thus,astheproportionofinsidersdecreases, Computez foreachoutcomedenotedby
|                |               |          |          |         |             |            |                  | 6         | i         |                         |     |     |     |     |     |
| -------------- | ------------- | -------- | -------- | ------- | ----------- | ---------- | ---------------- | --------- | --------- | ----------------------- | --- | --- | --- | --- | --- |
| b e tt i n g m | a rk e t s    | w it h o | d d st h | a t are | c l o s er  | to f a i r | o d d s s h o ul | d         |           | c2                      |     |     |     |     |     |
|                |               |          |          |         |             |            |                  | z =       | (s− 1 ) ( | i − s)                  |     |     |     |     |     |
|                |               |          |          |         |             |            |                  | i         | s( c 2    | − 1 )                   |     |     |     |     |     |
| b e l e s s    | ac c u r a te | b e c au | s e t h  | e re sh | o u l d b   | e l e s s  | i n s id e r s   | i n       | i         |                         |     |     |     |     |     |
|                |               |          |          |         |             |            |                  | Computeyˆ |           | foreachoutcomedenotedby |     |     |     |     |     |
| that market.   | However,      |          | we found | no      | significant |            | correlation      | 7         | i         |                         |     |     |     |     |     |
(cid:114)
|     |     |     |     |     |     |     |     |     |     | x−  | 2   |     |     |     |     |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
between booksum and the accuracy of the betting odds, z 2+4(1−zi) i −zi
|     |     |     |     |     |     |     |     | yˆ = | i   |     | s   |     |     |     |     |
| --- | --- | --- | --- | --- | --- | --- | --- | ---- | --- | --- | --- | --- | --- | --- | --- |
becauseasexplainedlaterinTable3,thecorrelationbetween i 2(1−zi)
booksum and accuracy for all conversion methods has a Computenormaliserdenotedbyt∗ = 1 (cid:80)k yˆ
|     |     |     |     |     |     |     |     | 8   |     |     |     |     | i=1 | i   |     |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
t
p-value greater than 0.05, which does not support Shin Normaliseprobabilitiesdenotedbyy¯ˆ= yˆ
|                         |     |     |     |     |     |     |     | 9         |     |     |     |     | t ∗ |     |     |
| ----------------------- | --- | --- | --- | --- | --- | --- | --- | --------- | --- | --- | --- | --- | --- | --- | --- |
| conversion’sassumption. |     |     |     |     |     |     |     | returny¯ˆ |     |     |     |     |     |     |     |
10
| Proposition | 1.   | As the   | proportion |           | of insiders |     | decreases, |               |     |         |         |            |     |         |     |
| ----------- | ---- | -------- | ---------- | --------- | ----------- | --- | ---------- | ------------- | --- | ------- | ------- | ---------- | --- | ------- | --- |
| the betting | odds | approach |            | fair odds | under       | the | numerical  |               |     |         |         |            |     |         |     |
|             |      |          |            |           |             |     |            | The numerical |     | variant | of Shin | conversion |     | defines | the |
variantoftheShinConversion,whenthereisonesuccessful
impliedprobabilitiesyˆas:
outcome.
(cid:113)
|     |     |     |     |     |     |     |     |     |     | z2  | +4(1−z | )x−2 | −z  |     |     |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | ------ | ---- | --- | --- | --- |
|     |     |     |     |     |     |     |     |     |     |     | β      | β s  | β   |     |     |
yˆ=
|     |     |     |     |     |     |     |     |     |     |     | 2(1−z | )   |     |     |     |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | ----- | --- | --- | --- | --- |
β
Proof. UsingthesameinputandnotationsasAlgorithm2:
|     |     |     |       |     |          |      |     | Weexaminethebehaviourofsasz |      |            |       | →0.Takethelimit: |     |           |      |
| --- | --- | --- | ----- | --- | -------- | ---- | --- | --------------------------- | ---- | ---------- | ----- | ---------------- | --- | --------- | ---- |
|     |     |     |       |     |          |      |     |                             |      | (cid:113)  |       |                  |     | (cid:113) |      |
|     |     |     |       |     | k        |      |     |                             |      |            |       | )x− 2            |     |           | x− 2 |
|     |     |     | 1     |     | (cid:88) |      |     |                             |      | z 2 +4(1−z |       | −z               |     | 4·        | x −1 |
|     | x−  | 1 = | , and | s=  |          | x− 1 |     |                             |      | β          |       | β s              | β   |           | s    |
|     | i   |     |       |     |          | i    |     | lim yˆ=                     | lim  |            |       |                  | =   |           | = √  |
|     |     | x   | i     |     |          |      |     | zβ→0                        | zβ→0 |            | 2(1−z | )                |     | 2         | s    |
|     |     |     |       |     | i=1      |      |     |                             |      |            |       | β                |     |           |      |
Preparedusingsagej.cls

4 JournalTitleXX(X)
Summingoveralli,weget: Summingtheseprobabilities:
(cid:88) k (cid:88) k x−1 1 (cid:88) k s √
z li → m 0 yˆ i = √i s = √ s x− i 1 = √ s = s (cid:88) k y¯ˆ = (cid:88) k (cid:18) x− i 1 ·t (cid:19) = t (cid:88) k x−1 = t ·s=t
i=1 i=1 i=1 i s s i s
i=1 i=1 i=1
Sincetheimpliedprobabilitiesmustsumto1whenthere
isonesuccessfuloutcome: Notices=timpliesthebooksumisequaltothenumber
ofsuccessfuloutcomes.
(cid:88) k √ Thus, as z i →0, we have s=t. In other words, as the
yˆ =1 ⇒ s=1 ⇒ s=1
i proportion of insider bettors approaches zero, betting odds
i=1 approach fair odds under the analytical variant of Shin
Thus, as z →0, we have s→1. In other words, as the Conversion.
β
proportion of insider bettors approaches zero, betting odds
Power Conversion Power conversion Clarke et al. (2017)
approach fair odds when there is one successful outcome,
raises the inverse betting odds of all outcomes to the same
underthenumericalvariantoftheShinConversion.
constantpowerofβ toconvertbettingoddstoprobabilities.
Proposition2. Astheproportionofinsidersdecreases,the The power conversion is a numerical solution defined
bettingoddsapproachfairoddsundertheanalyticalvariant in Algorithm 4, which assumes a power-law relationship
oftheShinConversion. between the betting odds and probabilities without an
intercept term. We found empirical evidence that this is an
Proof. UsingthesameinputandnotationsasAlgorithm3:
invalid assumption because, as explained later in Table 4,
the mean value of the intercept term was below 1 for
k
x−1 = 1 , and s= (cid:88) x−1 all bookmakers, which contradicts the power conversion’s
i x i i assumption.
i=1
Definethecomplementtermforeachoutcomeas:
Algorithm4:PowerConversion
c i =x− i 1−(s−x− i 1)=2x− i 1−s 1 Input:Numberofpossibleoutcomesdenotedbyk;
Inputvectorofbettingoddsdenotedby
Theinsidertradingparameterz i iscomputedas: x=[x 1 ,x 2 ,...,x k ];Numberofsuccessfuloutcomes
denotedbyt;Powerconstantdenotedbyβ;Small
(s−1)(c2−s)
z = i incrementalstepsforpowerconstantdenotedbyα
i s(c2−1)
i boundedα>0
Theintermediateimpliedprobabilitiesyˆ aregivenby: 2 Output:Outputvectorofimpliedprobabilities
i
denotedbyyˆ=[yˆ ,yˆ ,...,yˆ ]
1 2 k
(cid:113)
yˆ = z i 2+4(1−z i )x− i s 2 −z i 3 G x e − tt 1 he = v [ e x c − to 1 r , o x f − i 1 n , v . e .. r , s x e − o 1 d ] d . s T d h e is no is te c d om by putedby
i 2(1−z i ) x−1 = 1 1 2 k
x
Thenthenormalisedimpliedprobabilitiesare: 4 β =1.0
5 while (cid:80)k i=1 x− i β >tdo
y¯ˆ = x− i 1 , where t∗ = 1(cid:88) k x−1 6 β ←β+α
i t∗ t i 7 end
i=1
8
yˆ=x−β
Weexaminethebehaviourasz i →0.Takethelimit: 9 returnyˆ
(cid:113)
4·
x−
i
2
x−1
lim yˆ = s = √i
zi→0 i 2 s Generalised Linear Models
Therefore: Generalised linear models that use historical betting data to
fit a model before converting betting odds to probabilities.
(cid:88) k (cid:88) k x−1 s √ This group includes multinomial logistic regression Baxter
lim yˆ = √i = √ = s
zi→0
i=1
i
i=1
s s (1990), ordered logistic regression McCullagh (1980), and
a power law regression approach Clauset et al. (2009).
Thenormalisationfactorbecomes:
Generalisedlinearmodelstypicallyachievehigheraccuracy
√ thanodds-onlymethods,butrequireusefulhistoricaldata.
k
t∗ =
1(cid:88)
yˆ −−−→
s
Multinomial logistic regression Baxter (1990) attempts
t
i=1
i zi→0 t to capture the relationship between each combination
of categorical betting odds and categorical outcome.
Thus,thenormalisedprobabilitiesare:
However,underEMH,bettingoddshasalreadyadjustedfor
x−1 information about other betting odds; because all relevant
y¯ˆ i = y t ˆ ∗ i − z − i→ −→ 0 √ √ i s s = x− i s 1 ·t i r n efl fo e r c m te a d ti i o n n th a e b b o e u t t tin a go sp d o d r s ts un o d u er tc E o M me H. is assumed to be
t
Preparedusingsagej.cls

PROPOSEDMETHODS 5
Ordered logistic regression McCullagh (1980) attempts Algorithm 5: Odds-Only-Equal-Profitability-
to capture the ordinal relationship between betting odds. ConfidenceMethod
But under EMH, betting odds have already adjusted for the
1 Input:Numberofpossibleoutcomesdenotedbyk;
ordinalrelationshipbetweenbettingodds.
Inputvectorofbettingoddsdenotedby
Power law regression Clauset et al. (2009) models the x=[x ,x ,...,x ];Numberofsuccessfuloutcomes
1 2 k
relationshipbetweentheindependentvariableanddependent denotedbyt
variableusingthepowerfunction.Butbecausetheoutputis
2 Output:Outputvectorofimpliedprobabilities
continuous, we cannot directly use power law regression to denotedbyyˆ=[yˆ ,yˆ ,...,yˆ ]
1 2 k
convertbettingoddstocategoricalprobabilities.
3 Getthevectorofinverseoddsdenotedby
The final function of the Power Law Regression is yˆ= x−1 =[x−1,x−1,...,x−1].Thisiscomputedby
exp(β 0 )X−β whereX denotestheindependentvariable(s); x−1 = 1 1 2 k
y denotes the dependent variable; β ,β denotes the x
0 4 Getthevectorofstandarderrors(SE)forinverseodds
coefficients;yˆdenotesthepredictedvalues.
denotedbyσ =[σ ,σ ,...,σ ].Thisiscomputedby
1 2 k
In summary, none of the existing odds-only methods (cid:113)
σ =
x−1(1−x−1).Weassumetheamountof
convert betting odds to probabilities. To address this, x−1
independentbetsplacedonanoutcomehasalinear
we propose an odds-only method that converts betting
relationshipwiththeinverseoddsandthusthe
odds to probabilities in a manner that aligns with how
denominatorofthestandarderrorfunctionisx−1.
bookmakerssetthebettingodds.Ontheotherhand,existing
generalisedlinearmodelsusebettingoddsasrawinputdata, 5 GettheamountofSEbywhichallinverseodds
shouldbedecreasedtoreachtheimplied
which results in an attempt to capture relationships already
probabilitiestohaveequalconfidenceinprofitability
captured by the betting odds under EMH. In contrast, we
foreachoutcome.Thisisdenotedbyz.Thisis
propose a generalised linear model that attempts to correct
t r h el e at f i a o v n o s u h r ip it s e-l a o lr n e g a s d h y ot ca b p ia tu s re w d ith b o y ut th a e tte b m et p ti t n in g g o t d o ds ca u p n tu d r e e r
6 if
c
∀
o
i
m
z
pu
<
ted x−
i
b 1 y
t
z
he
=
n
((cid:80) (cid:80) k i=1 k i= x 1 − i σ 1 i )−t
EMH. σi
7 Gettheoutputvectorofimpliedprobabilities.
Thisiscomputedbyyˆ=x−1−zσ
Proposed Methods 8 end
9 else
We propose two novel methods for converting betting odds
10 RunAlgorithm1fromscratch
intoprobabilities.Anodds-onlymethodthatconvertsbetting
11 end
oddstoprobabilitiesthatdoesnotrequireanyhistoricaldata
12 returnyˆ
formodelfitting,andageneralisedlinearmodelthatutilises
historical data for model fitting and then converts betting
oddstoprobabilities.
Proof. UsingthesameinputandnotationsasAlgorithm5:
1
Our Proposed x−1 =
i x
Odds-Only-Equal-Profitability-Confidence i
Method (OO-EPC) Let the vector of weights that is proportional to the amount
ofindependentbetsplacedbedenotedasb=[b ,b ,...,b ].
1 2 k
We propose a novel odds-only method that reduces all
Noticethattheprofitforthebookmakergivenoutcomej
inverse odds by the same amount of standard errors to
issuccessfulcanbecomputedby:
convert betting odds to probabilities, so bookmakers have
thesamelevelofconfidenceforeachoutcomethattheodds 1− b j x j
cannot provide a long-term profit for bettors. Specifically, (cid:80)k b
i=1 i
we compute z, which is the amount of standard errors each
outcome’s inverse betting odds should be reduced by such Thus, when bookmakers generate the same profit for
that the sum of the probabilities of all outcomes equals themselvesregardlessoftheoutcome:
the number of successful outcomes. Thus, our proposed
b x b x b x
OO-EPC method analytically converts betting odds to 1− 1 1 =1− 2 2 =...=1− k k
(cid:80)k
b
(cid:80)k
b
(cid:80)k
b
probabilities,asdefinedinAlgorithm5. i=1 i i=1 i i=1 i
Thegoalofbookmakers,accordingtoSumpter(2016),is Simplifiesto:
to generate the same profit regardless of the outcome. As
b x =b x =...=b x
proven by Proposition 3, this goal of bookmakers implies 1 1 2 2 k k
that the amount of independent bets placed on an outcome Thus,whenb =x−1, ∀iweget:
hasalinearrelationshipwithinverseodds.Asaresultofthis i i
implication, the denominator of the standard error function x−1x =x−1x =...=x−1x =1
1 1 2 2 k k
issettotheinverseoddsasshownonstep4ofAlgorithm5.
Therefore, when the bookmakers generate the same profit
Proposition 3. The same profit for the bookmaker for themselves regardless of the outcome, the amount of
regardless of the outcome implies a linear relationship independentbetsplacedoneachoutcomeisproportionalto
betweentheamountofindependentbetsplaced. theinverseoddsofeachoutcome.
Preparedusingsagej.cls

| 6    |                |     |     |             |       |          |           |     |     |                                  |     | JournalTitleXX(X) |     |     |     |
| ---- | -------------- | --- | --- | ----------- | ----- | -------- | --------- | --- | --- | -------------------------------- | --- | ----------------- | --- | --- | --- |
| Step | 5 of Algorithm |     | 5   | intuitively | means | that the |           |     |     |                                  |     |                   |     |     |     |
|      |                |     |     |             |       |          | Algorithm |     | 6:  | Favourite-Longshot-Bias-Adjusted |     |                   |     |     |     |
bookmakers have equal confidence in the profitability of GeneralisedLinearModel
eachoutcome’sbettingodds,becausetheinverseoddsofall
Input:X−1:columnvectorsofinversebettingodds
x−1,
outcomes, are decreased by the same amount of each foreachcategory;Y:matrixoflabelswhere
outcome’sstandarderrors,zσ.
eachrowisaone-hotvectorfortheoutcome
Theconstraintonstep6ofAlgorithm5intuitivelyrequires
ofthegivengame;α:learningrate
that betting markets have a booksum slightly greater than ¯ˆ:matrixofestimated
Output:β:coefficient;Y
| 1. If this | constraint | is  | not satisfied | in  | a given | market, our |     |     |     |     |     |     |     |     |     |
| ---------- | ---------- | --- | ------------- | --- | ------- | ----------- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
probabilities
proposedOO-EPCmethodwilloutputnegativeprobabilities,
1 repeat
| so in our | experiments, |     | we used | the | multiplicative | method |     |     |     |     |     |     |     |     |     |
| --------- | ------------ | --- | ------- | --- | -------------- | ------ | --- | --- | --- | --- | --- | --- | --- | --- | --- |
Computethetemporaryestimatedprobabilities:
| whentheconstraintwasdissatisfied.Inourhistoricaldataset |     |     |     |     |     |     | 2   |     |     |     |     |     |     |     |     |
| ------------------------------------------------------- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
Yˆ
=X−β;
| of betting | odds | and outcomes |     | for 90,014 | football | matches |     |     |     |     |     |     |     |     |     |
| ---------- | ---- | ------------ | --- | ---------- | -------- | ------- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
Normalisethetemporaryestimatedprobabilities
| across five | different | bookmakers |     | from | the 2012 | to 2024 | 3   |     |     |     |     |     |     |     |     |
| ----------- | --------- | ---------- | --- | ---- | -------- | ------- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
foreachrow:
seasons,theconstraintwassatisfiedfor>99.9%ofthetime,
s o t h e p r o p o s e d O O - E P C m et h o d a l m o s t never becomes Yˆ
¯ˆ
e qu i v ale n t t o t h e m u lt ip l ic ati ve c o n ve r s io n . Y = ij
|     |     |     |     |     |     |     |     |     |     | ij  | (cid:80)k | Yˆ  |     |     |     |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --------- | --- | --- | --- | --- |
|     |     |     |     |     |     |     |     |     |     |     | j=1       | ij  |     |     |     |
Our Proposed
|                                  |     |     |     |     |             |     |     |     | fori=1,2,...,n, |     |     | j =1,2,...,k |     |     |     |
| -------------------------------- | --- | --- | --- | --- | ----------- | --- | --- | --- | --------------- | --- | --- | ------------ | --- | --- | --- |
| Favourite-Longshot-Bias-Adjusted |     |     |     |     | Generalised |     |     |     |                 |     |     |              |     |     |     |
4 Computelog-likelihood:
| Linear                                                | Model | (FL-GLM) |     |     |     |     |     |     |     |     |                  |     |     |     |     |
| ----------------------------------------------------- | ----- | -------- | --- | --- | --- | --- | --- | --- | --- | --- | ---------------- | --- | --- | --- | --- |
| Wealsoproposeanovelgeneralisedlinearmodelthatutilises |       |          |     |     |     |     |     |     |     |     | n k              |     |     |     |     |
|                                                       |       |          |     |     |     |     |     |     |     |     | (cid:88)(cid:88) |     | ¯ˆ  |     |     |
historical data. As proven by Proposition 4, the proposed lnL= Y ij lnY ij
| FL-GLM     | can be | viewed   | as  | a variant | of the | power law   |     |                  |     |     | i=1j=1 |     |     |     |     |
| ---------- | ------ | -------- | --- | --------- | ------ | ----------- | --- | ---------------- | --- | --- | ------ | --- | --- | --- | --- |
| regression | model  | in which | the | intercept | term   | is adaptive | to  |                  |     |     |        |     |     |     |     |
|            |        |          |     |           |        |             |     | Computegradient∇ |     |     | L;     |     |     |     |     |
ensure that the output probabilities sum to the number of 5 β
successful outcomes. Our proposed FL-GLM firstly raises 6 Updatecoefficients:β ←β+α∇ β L;
untilconvergence;
| theinversebettingoddsofalloutcomestothesameconstant |     |     |     |     |     |     | 7   |     |     |     |     |     |     |     |     |
| --------------------------------------------------- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
¯ˆ
| power,inasimilarwaytothepowerconversion.Secondly,it |     |     |     |     |     |     | returnβ,Y |     |     |     |     |     |     |     |     |
| --------------------------------------------------- | --- | --- | --- | --- | --- | --- | --------- | --- | --- | --- | --- | --- | --- | --- | --- |
8
| performs      | the multiplicative |        | conversion |               | to ensure | the output   |     |     |     |     |     |     |     |     |     |
| ------------- | ------------------ | ------ | ---------- | ------------- | --------- | ------------ | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| probabilities | sum                | to the | number     | of successful |           | outcomes, as |     |     |     |     |     |     |     |     |     |
definedinAlgorithm6.
|     |     |     |     |     |     |     | Notice |     | our proposed | FL-GLM |     | has only | one | parameter, |     |
| --- | --- | --- | --- | --- | --- | --- | ------ | --- | ------------ | ------ | --- | -------- | --- | ---------- | --- |
Proposition 4. Our proposed FL-GLM is equivalent to whereasthemultinomialandorderedlogisticgeneralisedlin-
powerlawregressionwhenexp(β )= 1 . ear models have significantly more parameters. This makes
|     |     |     |     | 0   | (cid:80)k X−β |     |     |     |     |     |     |     |     |     |     |
| --- | --- | --- | --- | --- | ------------- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
|     |     |     |     |     | j=1           | ij  |     |     |     |     |     |     |     |     |     |
ourproposedFL-GLMsignificantlymoreinterpretable.And
Proof. Using the same input and notations as Algorithm 6, the single parameter of our proposed FL-GLM, the fitted
|     |     |     |     |     |     |     | power | constant | directly | measure |     | the amount | of  | favourite- |     |
| --- | --- | --- | --- | --- | --- | --- | ----- | -------- | -------- | ------- | --- | ---------- | --- | ---------- | --- |
whentheintercepttermofthepowerlawregression,denoted
byexp(β ),isreplacedbyanintercepttermthatnormalises longshot bias for the given dataset. Because when β =1,
0
the categorical probabilities so that they sum to the number it is equivalent to the multiplicative conversion as proven
1
ofsuccessfuloutcomes,denotedby ,weget: by Property 5, which assumes the favourite-longshot bias
|     |     |     |     | (cid:80)k | X−β |     |     |     |     |     |     |     |     |     |     |
| --- | --- | --- | --- | --------- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
j=1 ij does not exist; when β >1, it disproportionately reduces
1 the probability of longshots in an attempt to adjust for the
|      |       | exp(β | )=          |       |                |        |                    |     |                    |            |         |        |            |            |     |
| ---- | ----- | ----- | ----------- | ----- | -------------- | ------ | ------------------ | --- | ------------------ | ---------- | ------- | ------ | ---------- | ---------- | --- |
|      |       |       | 0 (cid:80)k | X−β   |                |        |                    |     |                    |            |         |        |            |            |     |
|      |       |       |             |       |                |        | favourite-longshot |     |                    | bias. This | implies | the    | greater    | the β, the |     |
|      |       |       |             | j=1   | ij             |        |                    |     |                    |            |         |        |            |            |     |
|      |       |       |             |       |                |        | greater            | the | favourite-longshot |            | bias    | in the | historical | betting    |     |
| When | exp(β | )=    | 1           | , the | final function | of our |                    |     |                    |            |         |        |            |            |     |
0 (cid:80)k X−β oddsusedforfitting.Also,ourproposedFL-GLMbecomes
j=1 ij
proposedFL-GLMcanbeexpressedas: equivalent to the power conversion when the normalisation
termis1,asprovenbyProperty6.
|     | Yˆ  |     |     | −β  |        |      | Property |     | 5. Our | proposed | FL-GLM |     | is equivalent |     | to  |
| --- | --- | --- | --- | --- | ------ | ---- | -------- | --- | ------ | -------- | ------ | --- | ------------- | --- | --- |
| ¯ˆ  |     | i   | X   |     |        |      |          |     |        |          |        |     |               |     |     |
| Y   | =   | =   |     | i   | =exp(β | )X−β |          |     |        |          |        |     |               |     |     |
i (cid:80)k Yˆ (cid:80)k X−β 0 i multiplicativeconversionwhenβ =1.0.
|     | j=1 | ij  | j=1 | ij  |     |     |     |     |     |     |     |     |     |     |     |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
)X−βisequivalenttothefinalfunction Proof. Using the same input and notations as step 3
Noticethatexp(β
|     |     | 0   | i   |     |     |     |     |     |     |     |     |     |     |     |     |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
ofpowerlawregression. Algorithm 6, when X i =xandβ =1.0, the final function
ofourproposedFL-GLMcanbeexpressedas:
| Thus, | Proposition | 4   | proves | that our | proposed | FL-GLM |     |     |     |     |     |     |     |     |     |
| ----- | ----------- | --- | ------ | -------- | -------- | ------ | --- | --- | --- | --- | --- | --- | --- | --- | --- |
|       |             |     |        |          |          |        |     | Yˆ  |     | −β  |     | −1  |     |     |     |
is an extension of the existing power law regression. ¯ˆ X X x−1
|     |     |     |     |     |     |     | Y = |     | i = | i   | =   | i   | =   |     | =yˆ |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
The intercept term of our proposed FL-GLM adaptively i (cid:80)k Yˆ (cid:80)k X−β (cid:80)k (cid:80)k
|            |                 |     |               |     |         |               |     |     |     |     |     |     | X−1 | x−1 |     |
| ---------- | --------------- | --- | ------------- | --- | ------- | ------------- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
|            |                 |     |               |     |         |               |     | j=1 | ij  | j=1 | ij  | j=1 | ij  | j=1 | j   |
| normalises | the categorical |     | probabilities |     | so that | they sum      | to  |     |     |     |     |     |     |     |     |
| the number | of successful   |     | outcomes,     |     | whereas | the intercept |     |     |     |     |     |     |     |     |     |
x−1
term of the existing power law regression is an explicit Notice that =yˆ is the final function of
|     |     |     |     |     |     |     |     |     | (cid:80)k | x−1 |     |     |     |     |     |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --------- | --- | --- | --- | --- | --- | --- |
j=1 j
| parameter. |     |     |     |     |     |     | multiplicativeconversion(Algorithm1). |     |     |     |     |     |     |     |     |
| ---------- | --- | --- | --- | --- | --- | --- | ------------------------------------- | --- | --- | --- | --- | --- | --- | --- | --- |
Preparedusingsagej.cls

| EXPERIMENTS |     |     |     |     |     |     |     |     |     |     |     |     |     |     | 7   |
| ----------- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
Thus,Property5provesthatthemultiplicativeconversion Proposition7. Log-losscapturesbookmakers’profitability
assumes the power term of our proposed FL-GLM can be becauseitisderivedfromthepayoutratio.
assumedtobe1.
|     |     |     |     |     |     |     |     | Proof. Foragivenwinningoutcome,letx |     |     |     |     | andx |     | denote |
| --- | --- | --- | --- | --- | --- | --- | --- | ----------------------------------- | --- | --- | --- | --- | ---- | --- | ------ |
|     |     |     |     |     |     |     |     |                                     |     |     |     |     | A    | B   |        |
Property6. OurproposedFL-GLMisequivalenttopower the betting odds for bookmakers A and B, respectively.
conversionwhenβisreplacedbyavectorofparametersthat
Then,thepayoutratioofbookmakerArelativetobookmaker
| resultsinthenormalisationtermequalto1. |     |          |           |           |     |           |     | Bisexpressedas: |     |     |     |     |     |     |     |
| -------------------------------------- | --- | -------- | --------- | --------- | --- | --------- | --- | --------------- | --- | --- | --- | --- | --- | --- | --- |
|                                        |     |          |           |           |     |           |     |                 |     | u=x | /x  | .   |     |     |     |
|                                        |     |          |           |           |     |           |     |                 |     |     | B   | A   |     |     |     |
| Proof. Using                           |     | the same | input and | notations | as  | Algorithm | 6,  |                 |     |     |     |     |     |     |     |
Thus,payoutperwinningunitforbookmakerBisu-times
| notice that | for | the final | function | of our | proposed | FL-GLM, |     |     |     |     |     |     |     |     |     |
| ----------- | --- | --------- | -------- | ------ | -------- | ------- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
thatofbookmakerA,relativetobookmakerBisu.
| when the | normalisation |     | term is | removed, | and | β is replaced |     |                |     |             |         |           |     |     |       |
| -------- | ------------- | --- | ------- | -------- | --- | ------------- | --- | -------------- | --- | ----------- | ------- | --------- | --- | --- | ----- |
|          |               |     |         |          |     |               |     | The difference |     | in log-loss | between | bookmaker |     | A   | and B |
byavectorofparametersβ,weget:
forthegivenoutcomecanbeexpressedas:
|     |     |     | −βi  | ¯ˆ  |     |     |     |     |     |                    |     |     |     |     |     |
| --- | --- | --- | ---- | --- | --- | --- | --- | --- | --- | ------------------ | --- | --- | --- | --- | --- |
|     |     |     | X =Y | i   |     |     |     |     | v   | =−ln(x−1)+ln(x−1). |     |     |     |     |     |
|     |     |     | i    |     |     |     |     |     |     |                    | B   |     | A   |     |     |
¯ˆ,
| Thus, | when | X =x | and X−β | =Y  | the final | function | of  |                                                   |     |     |     |     |     |     |     |
| ----- | ---- | ---- | ------- | --- | --------- | -------- | --- | ------------------------------------------------- | --- | --- | --- | --- | --- | --- | --- |
|       |      | i    |         |     |           |          |     | Forthegivenoutcome,thedifferenceinlog-lossbetween |     |     |     |     |     |     |     |
ourproposedFL-GLMcanbeexpressedas:
|     |     |     |     |     |     |     |     | bookmaker    | A and | B can    | be used      | to derive | the       | payout | ratio |
| --- | --- | --- | --- | --- | --- | --- | --- | ------------ | ----- | -------- | ------------ | --------- | --------- | ------ | ----- |
|     |     |     |     |     |     |     |     | of bookmaker | A     | relative | to bookmaker |           | B because | we     | can   |
¯ˆ
|           |     | Y =X                                   | −βi =x−β | =yˆ |     |     |     |                 |     |            |     |     |     |     |     |
| --------- | --- | -------------------------------------- | -------- | --- | --- | --- | --- | --------------- | --- | ---------- | --- | --- | --- | --- | --- |
|           |     | i                                      | i        |     |     |     |     | deriveufromvby: |     |            |     |     |     |     |     |
| Noticex−β |     | =yˆisthefinalfunctionofpowerconversion |          |     |     |     |     |                 |     | u=exp(−v). |     |     |     |     |     |
(Algorithm4).
Thus,thedifferenceinmeanlog-lossbetweenbookmaker
Thus, Property 6 proves that the power conversion AandBcanbeusedtoderivethemeanpayoutratiobetween
assumes the normaliser term of our proposed FL-GLM can bookmakerAandBunderfairodds.
beassumedtobe1.
Theremainderisorganisedasfollows:Section8evaluates
| In summary,          |              | our | proposed         | OO-EPC         |         | method     | is  |               |               |              |               |          |              |             |     |
| -------------------- | ------------ | --- | ---------------- | -------------- | ------- | ---------- | --- | ------------- | ------------- | ------------ | ------------- | -------- | ------------ | ----------- | --- |
|                      |              |     |                  |                |         |            |     | the accuracy  | of            | our proposed |               | methods. | We           | evaluate    | the |
| theoretically-driven |              | to  | ensure           | each           | outcome | provides   |     |               |               |              |               |          |              |             |     |
|                      |              |     |                  |                |         |            |     | estimated     | probabilities |              | implied       | by       | our proposed |             | OO- |
| the same             | confidence   |     | in profitability |                | for the | bookmaker; |     |               |               |              |               |          |              |             |     |
|                      |              |     |                  |                |         |            |     | EPC method    | in            | comparison   | to            | those    | implied      | by existing |     |
| whereas              | our proposed |     | FL-GLM           | is data-driven |         | to adjust  | for |               |               |              |               |          |              |             |     |
|                      |              |     |                  |                |         |            |     | counterparts, | as well       | as           | those implied | by       | our          | proposed    | FL- |
thefavourite-longshotbiasmeasuredfromhistoricalbetting
|     |     |     |     |     |     |     |     | GLM in | comparison | to  | its existing | counterparts. |     | Section | 8   |
| --- | --- | --- | --- | --- | --- | --- | --- | ------ | ---------- | --- | ------------ | ------------- | --- | ------- | --- |
oddsdatawhenitisavailable.
|     |     |     |     |     |     |     |     | tests the   | assumptions | made         | by existing |     | odds-only | methods.   |     |
| --- | --- | --- | --- | --- | --- | --- | --- | ----------- | ----------- | ------------ | ----------- | --- | --------- | ---------- | --- |
|     |     |     |     |     |     |     |     | We test the | Shin        | conversion’s | assumption  |     | that      | bookmakers |     |
Experiments with smaller expected losses imply less accurate betting
odds.Wealsotestthemultiplicativeandpowerconversions’
| Experiments                          |        | were conducted |         | for      | all matches |                | during |                     |        |                |         |              |        |             |     |
| ------------------------------------ | ------ | -------------- | ------- | -------- | ----------- | -------------- | ------ | ------------------- | ------ | -------------- | ------- | ------------ | ------ | ----------- | --- |
|                                      |        |                |         |          |             |                |        | assumptions         | by     | testing        | whether | our proposed |        | FL-GLM’s    |     |
| the 2012                             | to     | 2024 football  | seasons |          | that were   | available      |        |                     |        |                |         |              |        |             |     |
|                                      |        |                |         |          |             |                |        | power constant      |        | and normaliser |         | terms        | can be | assumed     | to  |
| on football-data.co.uk               |        |                |         | Buchdahl | (2024),     |                | which  |                     |        |                |         |              |        |             |     |
|                                      |        |                |         |          |             |                |        | be 1, respectively. |        | Section        | 8 test  | the draw     | bias   | noticed     | by  |
| covered                              | 90,014 | football       | matches | across   |             | five different |        |                     |        |                |         |              |        |             |     |
|                                      |        |                |         |          |             |                |        | Sˇtrumbelj          | (2014) | for odds-only  |         | methods      | and    | generalised |     |
| bookmakers.                          |        | The bookmakers |         | were     | Bet365,     | Bet&Win,       |        |                     |        |                |         |              |        |             |     |
| Interwetten,Pinnacle,andWilliamHill. |        |                |         |          |             |                |        | linearmodels.       |        |                |         |              |        |             |     |
Thelog-lossfunctionisdefinedas:
|            |     |                     |     |     |     |     |     | Experiment | for | Accuracy | of  | Methods |     |     |     |
| ---------- | --- | ------------------- | --- | --- | --- | --- | --- | ---------- | --- | -------- | --- | ------- | --- | --- | --- |
| L(y,yˆ)=−1 |     | (cid:80)N (cid:80)3 |     |     |     |     |     |            |     |          |     |         |     |     |     |
y ij ln(yˆ ij ) Table 1 provides the mean log-loss under natural-log of the
|     | N   | i=1 | j=1 |     |     |     |     |     |     |     |     |     |     |     |     |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
convertedprobabilitiesforeachodds-onlymethodacrossthe
N
where denotes the total number of matches in our five bookmakers, to compare the accuracy of our proposed
dataset; j denotes the match outcome (home win, draw or OO-EPCmethodagainsttheexistingodds-onlymethods.A
awaywin);y isanindicatorvariablethatis1iftheactual two-tailed bootstrap significance test at the 0.05 level was
ij
outcome of the i-th match is class j, and 0 otherwise; yˆ ij usedtoidentifysignificantdifferences.
denotesthepredictedprobabilitythatthei-thmatchbelongs Our proposed OO-EPC method had a significantly
toclassj;lndenotesthecalculatednatural-log. superior log-loss than all other odds-only methods for the
|     |     |     |     |     |     |     |     | majority | of the | five bookmakers. |     | Numerical |     | variant | of  |
| --- | --- | --- | --- | --- | --- | --- | --- | -------- | ------ | ---------------- | --- | --------- | --- | ------- | --- |
We evaluate the estimated probabilities under the log- Shin and Power conversions significantly outperformed our
loss function for two main reasons. Firstly, because it is a proposedOO-EPCmethodfortheBet365bookmaker.Power
proper scoring function for accuracy evaluation, where the conversion significantly outperformed our proposed odds-
function is minimised when the estimated probabilities are onlyfortheWilliamHillbookmakeraswell.
the true probabilities. Secondly, it captures the profitability Table 2 provides the mean log-loss under natural-log of
of the estimated probabilities for bookmakers as proven by theestimatedprobabilitiesforeachgeneralisedlinearmodel
Proposition 7. Thus, it allows us to ignore the difference acrossthefivebookmakers,tocomparetheaccuracyofour
between accuracy and profitability Wunderlich and proposed FL-GLM against the existing generalised linear
Memmert (2020) because both are measured under the models. A two-tailed bootstrap significance test at the 0.05
| log-loss. |     |     |     |     |     |     |     | levelwasusedtoidentifysignificantdifferences. |     |     |     |     |     |     |     |
| --------- | --- | --- | --- | --- | --- | --- | --- | --------------------------------------------- | --- | --- | --- | --- | --- | --- | --- |
Preparedusingsagej.cls

8 JournalTitleXX(X)
Odds-Only Method Bet365 Bet&Win Interwetten Pinnacle William Hill
Multiplicative 1.00372 1.00417 1.00575 1.00449 1.00425
Numerical Shin 1.00336 1.00356 1.00477 1.00432 1.00360
Analytical Shin 1.00362 1.00368 1.00479 1.00430 1.00404
Power 1.00334 1.00350 1.00455 1.00431 1.00349
Our Proposed 1.00341 1.00349 1.00449 1.00428 1.00359
Table1. ForeachOdds-OnlyMethod,themeanlog-lossundernatural-logoftheconvertedprobabilitieswascomputedforeach
ofthefivebookmakers.Log-lossscoresinboldindicatewhenourproposedOO-EPCmethodsignificantlyoutperformedother
odds-onlymethodsorwhenotherodds-onlymethod(s)significantlyoutperformedourproposedOO-EPCmethod.Weuseda
two-tailedbootstrapsignificancetestata0.05threshold.
Our proposed FL-GLM had a significantly superior Experiment for Draw Bias in Methods
log-loss than all other generalised linear models for all
Figure 1 illustrates the expected drawn matches implied by
five bookmakers. This outperformance suggests that our
each odds-only method and the actual number of drawn
regression approach, adjusts for the favourite-longshot bias
matches, for each of the five bookmakers’ datasets of
moreeffectivelythantheexistinggeneralisedlinearmodels.
historicalbettingodds.
All the odds-only methods that attempt to adjust for the
Experiment for Assumptions of Existing
favourite-longshotbias,whicharenumericalShin,analytical
Odds-Only Methods Shin,power,andourproposedmethod,tendtounderestimate
thenumberofdraws.
Table 3 provides the correlation between accuracy of
converted probabilities and the bookmakers’ margins under Basedonatwo-tailedPoissonsignificancetestatthe0.05
eachodds-onlymethod.Foreachcombinationofbookmaker level, we found that for Bet 365, numerical Shin, analytical
and season, we calculated the correlation between mean Shin,power,andourproposedmethodimpliedsignificantly
log-lossundernatural-logoftheconvertedprobabilitiesand fewernumberofdrawsthantheactualnumber.ForBet&Win
the average booksum. The table provides the correlation and Interwetten, it was analytical Shin, power, and our
coefficient between log-loss and booksum for each odds- proposed method. For Pinnacle and William Hill, it was
only method, along with the corresponding p-value for analyticalShin.
significance. In contrast, the expected number of draws implied by
All odds-only methods have small positive correlation the multiplicative method, which does not adjust for the
coefficients, with p-values significantly greater than 0.05, favourite–longshotbias,doesnotsignificantlydifferfromthe
and thus none are statistically significant. These results actualnumberofdrawsobservedforallfivebookmakers.
implythatwehavenoevidencetosupportShinconversion’s Wehypothesisethatthisimpliesthatdrawoutcomeshave
assumptionthatmarketswithfewerinsiderbettors,resultin a weaker favourite–longshot bias than decisive outcomes,
smaller booksums, have less accurate betting odds. In fact, where methods that attempt to adjust for the favourite-
because the correlation coefficients are all small positives, longshotbiasunderestimatedrawprobabilitiesbecausedraw
we have insignificant evidence against Shin conversion’s outcomes tend to be longshots, and the favourite-longshot
assumption. biasfordrawoutcomesisoverestimatedbythosemethods.
Table 4 provides the key parameters of our proposed Figure 2 illustrates the expected drawn matches implied
favourite-longshot-bias-adjusted regression model for each by each generalised linear model and the actual number of
bookmaker. It shows the fitted power constant β for each drawn matches in each of the five bookmakers’ datasets of
bookmaker and the mean value of the normalisation term, historicalbettingodds.
which is the average of (cid:80) Yˆ , for that bookmaker. We Our proposed FL-GLM tends to underestimate the
j ij
use Property 5 and Property 6 of our proposed favourite- probabilityofdrawoutcomes.Basedonatwo-tailedPoisson
longshot-bias-adjusted regression to test the assumptions significance test at the 0.05 level, the expected number of
made by the multiplicative and power conversions; draws implied by our proposed FL-GLM is significantly
respectively. lowerthantheactualnumberofdrawsforBet365,Bet&Win,
The power constant β is above 1.0 for every bookmaker, Interwetten and William Hill. In contrast, the expected
rangingfrom1.06to1.15.Thenormalisationtermisbelow number of draws implied by the multinomial and ordered
1.0 in all cases, ranging from 0.95 to 0.98. These results logistic generalised linear models does not significantly
implylimitationsofthemultiplicativeandpowerconversion differfromtheactualnumberofdrawsobservedforallfive
methodsinadjustingforthebiasesinbettingodds.Because bookmakers.
themultiplicativeconversionassumesβ =1,andthepower We hypothesise that draw outcomes have a weaker
conversionassumesthenormaliserequals1.Incontrast,our favourite–longshot bias than decisive outcomes. And
findingsconfirmtheexistenceofthefavourite-longshotbias, because our proposed favourite-longshot-bias-adjusted gen-
since β >1 for all five bookmakers, and the significance eralised linear model applies a uniform favourite-longshot
ofanintercepttermforthepower-lawrelationshipbetween biasadjustmentacrossalloutcomes,weunderestimatedraw
betting odds and probabilities, since the mean value of the probabilities because draw outcomes tend to be longshots.
normalisationtermislessthan1forallfivebookmakers. Thus, we could enhance our proposed FL-GLM by fitting
Preparedusingsagej.cls

| DISCUSSIONS |     |     |     |     |     |     |     |     |     |     |     |     | 9   |
| ----------- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
Generalised Linear Model Bet365 Bet&Win Interwetten Pinnacle William Hill
| Multinomial  | Logistic |     |     | 1.00573 |     | 1.00601 |     | 1.00550 |     | 1.00557 |     | 1.00473 |     |
| ------------ | -------- | --- | --- | ------- | --- | ------- | --- | ------- | --- | ------- | --- | ------- | --- |
| Ordered      | Logistic |     |     | 1.00722 |     | 1.00766 |     | 1.00684 |     | 1.00680 |     | 1.00637 |     |
| Our Proposed |          |     |     | 1.00375 |     | 1.00404 |     | 1.00333 |     | 1.00306 |     | 1.00239 |     |
Table2. Foreachgeneralisedlinearmodel,themeanlog-lossundernatural-logoftheestimatedprobabilitieswascomputedfor
eachofthefivebookmakers.Log-lossscoresinboldindicatewhenourproposedFL-GLMsignificantlyoutperformedallother
generalisedlinearmodels.Weusedatwo-tailedbootstrapsignificancetestata0.05threshold.
ComparisonofExpectedNumberofDrawsimpliedbyEachOdds-OnlyMethodand
ActualNumberofDrawsundereachBookmaker
24500
|       | 9.57532 | 94632         |     | 6.38532 |         |       |     |     |     |                 |     | 8.38532 |               |
| ----- | ------- | ------------- | --- | ------- | ------- | ----- | --- | --- | --- | --------------- | --- | ------- | ------------- |
| 24000 |         |               |     |         |         | 43532 |     |     |     |                 |     |         |               |
|       | 6.99232 |               |     |         |         |       |     |     |     | 6.37332         |     |         |               |
|       |         |               |     | 2.24232 |         |       |     |     |     | 6.62232 41432   |     | 9.66232 |               |
|       |         |               |     |         |         |       |     |     |     | 6.33132 1.02132 |     |         |               |
|       |         | 3.59032       |     |         | 8.92032 |       |     |     |     |                 |     |         | 7.33032 42232 |
| 23500 |         | 8.60032 91132 |     |         | 6.58922 |       |     |     |     | 57032           |     | 9.52922 | 45032         |
7.17822
| swarDforebmuN |     |     |     |     |     |     | 8.21822 |     |     |     |     |     |     |
| ------------- | --- | --- | --- | --- | --- | --- | ------- | --- | --- | --- | --- | --- | --- |
| 23000         |     |     |     |     |     |     | 6.05422 |     |     |     |     |     |     |
82522
4.12222 2.67122
6.15022
22500
22000
21500
21000
|     | Bet365 |     |     | Bet&Win                 |                |     | Interwetten |                        |             | Pinnacle |     | WilliamHill |     |
| --- | ------ | --- | --- | ----------------------- | -------------- | --- | ----------- | ---------------------- | ----------- | -------- | --- | ----------- | --- |
|     |        |     |     |                         | Multiplicative |     |             | NumericalvariantofShin |             |          |     |             |     |
|     |        |     |     | AnalyticalvariantofShin |                |     |             |                        |             | Power    |     |             |     |
|     |        |     |     |                         | Ours(OO-EPC)   |     |             |                        | ActualDraws |          |     |             |     |
Figure1. ComparisonofexpectedNumberofDrawsimpliedbyeachOdds-OnlyMethodandtheActualDrawsundereach
bookmaker.Eachgivengroupofsixbarsrepresentanevaluationunderthegivenbookmaker;eachgivencolourrepresentsthe
amountofexpecteddrawsimpliedbythegivenodds-onlymethodortheactualnumberofdraws.
|                         |     | Correlationbetween |        |     |     |         |             |     |     | Outputβ of | Mean | (cid:80)k | Yˆ of |
| ----------------------- | --- | ------------------ | ------ | --- | --- | ------- | ----------- | --- | --- | ---------- | ---- | --------- | ----- |
| Odds-OnlyMethod         |     |                    |        |     |     | p-value |             |     |     |            |      |           | ij    |
|                         |     | Log-LossandBooksum |        |     |     |         | Bookmaker   |     |     |            |      |           | j=1   |
|                         |     |                    |        |     |     |         |             |     |     | FL-GLM     |      | FL-GLM    |       |
| Multiplicative          |     |                    | 0.1085 |     |     | 0.4093  |             |     |     |            |      |           |       |
| NumericalvariantofShin  |     |                    | 0.0744 |     |     | 0.5723  | Bet365      |     |     | 1.08       |      | 0.98      |       |
| AnalyticalvariantofShin |     |                    | 0.0828 |     |     | 0.5294  | Bet&Win     |     |     | 1.12       |      | 0.96      |       |
| Power                   |     |                    | 0.0672 |     |     | 0.6097  | Interwetten |     |     | 1.15       |      | 0.95      |       |
| OurProposed             |     |                    | 0.0661 |     |     | 0.6159  |             |     |     |            |      |           |       |
|                         |     |                    |        |     |     |         | Pinnacle    |     |     | 1.06       |      | 0.97      |       |
Table3. UndereachOdds-OnlyMethod,themeanlog-loss
undernatural-logoftheconvertedprobabilitiesandthemean WilliamHill 1.12 0.96
booksumwerecomputedforeachcombinationofbookmaker
|     |     |     |     |     |     |     | Table4. | ForeachBookmaker,theβvalueofourfitted |     |     |     |     |     |
| --- | --- | --- | --- | --- | --- | --- | ------- | ------------------------------------- | --- | --- | --- | --- | --- |
andseason.Thecorrelationbetweenthelog-lossandbooksum
FL-GLMisdisplayedontheOptimalβofFL-GLMcolumn,and
isdisplayedintheCorrelationbetweenLog-Lossand themeanvalueofthefinalnormalisertermofourfitted
|     |     |     |     |     |     |     |     |     |     |     |     | (cid:80)k | Yˆ  |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --------- | --- |
booksumcolumn.Thesignificanceofthecorrelationis proposedFL-GLMisdisplayedontheMean of
|                              |     |     |     |     |     |     |               |     |     |     |     | j=1 | ij  |
| ---------------------------- | --- | --- | --- | --- | --- | --- | ------------- | --- | --- | --- | --- | --- | --- |
| displayedinthep-valuecolumn. |     |     |     |     |     |     | FL-GLMcolumn. |     |     |     |     |     |     |
a power constant for draw outcomes separately from deci- enhance our work in Section 8, and results from public
sive outcomes to explicitly adjust for the weaker favourite- forecastingcompetitionstoexamineourodds-onlymethod’s
longshotbiasfordrawoutcomes. applicabilityunderreal-worlduncertaintyinSection8.
|     |     |     |     |     |     |     | Discussion |     | for Experiments |     |     |     |     |
| --- | --- | --- | --- | --- | --- | --- | ---------- | --- | --------------- | --- | --- | --- | --- |
Discussions
|     |     |     |     |     |     |     | Our | proposed | OO-EPC | method | outperforms |     | existing |
| --- | --- | --- | --- | --- | --- | --- | --- | -------- | ------ | ------ | ----------- | --- | -------- |
In this section, we discuss the results of our experiments counterpartsformostbookmakers,asshowninTable1.We
in Section 8, future work that can be done to significantly hypothesise that this is because other odds-only methods
Preparedusingsagej.cls

| 10  |     |     |     |     |     |     |     | JournalTitleXX(X) |
| --- | --- | --- | --- | --- | --- | --- | --- | ----------------- |
ComparisonofExpectedNumberofDrawsimpliedbyGeneralisedLinearModelsand
ActualNumberofDrawsundereachBookmaker
|       |     | 00911   |     | 7.73811 |     |     |         |     |
| ----- | --- | ------- | --- | ------- | --- | --- | ------- | --- |
|       |     | 9.79711 |     | 3.40811 |     |     | 8.48711 |     |
| 12000 |     |         |     |         |     |     | 5.25711 |     |
76711
02711
|     |     |     |     |     |     |     | 25611 | 4.30611 |
| --- | --- | --- | --- | --- | --- | --- | ----- | ------- |
42611
|               |     |       |     |     |         |     | 8.87411 | 47511   |
| ------------- | --- | ----- | --- | --- | ------- | --- | ------- | ------- |
| swarDforebmuN |     | 32511 |     |     |         |     |         |         |
|               |     |       |     |     | 6.98311 |     |         | 2.89311 |
3.14311
86311
11500
59111
3.74901
11000
10500
|     |     | Bet365 |     | Bet&Win |     | Interwetten | Pinnacle | WilliamHill |
| --- | --- | ------ | --- | ------- | --- | ----------- | -------- | ----------- |
MultinomialLogistic OrderedLogistic
|     |     |     |     |     | Ours(FL-GLM) | ActualDraws |     |     |
| --- | --- | --- | --- | --- | ------------ | ----------- | --- | --- |
Figure2. ComparisonofexpectedNumberofDrawsimpliedbyeachGeneralisedLinearModelandtheActualDrawsunder
eachbookmaker.Eachgivengroupoffourbarsrepresentanevaluationunderthegivenbookmaker;eachgivencolourrepresents
theamountofexpecteddrawsimpliedbythegivengeneralisedlinearmodelortheactualnumberofdraws.
make assumptions with no supportive evidence, whereas the extent of the favourite-longshot bias between groups of
our proposed OO-EPC method’s assumption aligns with betting odds. For example, we could measure the optimal
bookmakers’goals,asprovenbyProposition3. power constant values for different time periods to observe
Proposition 1 and Proposition 2 prove that the numerical howthefavourite-longshotbiaschangesovertime.
variantandanalyticalvariantoftheShinconversionassume
that bookmakers with smaller expected losses for bettors All odds-only methods that attempt to adjust for the
have less accurate betting odds. However, in Table 3, we favourite-longshotbiastendtounderestimatetheprobability
foundnostatisticallysignificantcorrelationbetweenaverage of draws, as shown on Figure 1. These methods assume
booksum and mean log-loss. Thus, we found no evidence the favourite-longshot bias exists to the same extent for
supporting the assumptions made by the numerical and all outcomes, including draws. Expected number of draws
analyticalvariantsoftheShinconversion. implied by the multiplicative conversion, which does not
Property 5 proved that the multiplicative conversion adjust for the bias, tends not to significantly deviate from
theactualnumberofdraws.Thissuggeststhatthefavourite-
| is equivalent | to  | the proposed | FL-GLM | when | the power |     |     |     |
| ------------- | --- | ------------ | ------ | ---- | --------- | --- | --- | --- |
longshotbiasisweakerfordrawoutcomesthanfordecisive
| constant                                          | is assumed | to be | 1, and | Property | 6 proved that |           |     |     |
| ------------------------------------------------- | ---------- | ----- | ------ | -------- | ------------- | --------- | --- | --- |
| thepowerconversionisequivalenttotheproposedFL-GLM |            |       |        |          |               | outcomes. |     |     |
whenthenormaliserisassumedtobe1.However,onTable4,
we found that the optimal power constant for our proposed Our proposed FL-GLM outperforms both multinomial
FL-GLM is greater than 1 for all bookmakers, and thus and ordered logistic regression, as shown on Table 2. We
we have no evidence supporting the assumption made by hypothesise that this is because both existing counterparts
multiplicative conversion. Also, on Table 4, we found that attempttocapturerelationshipsthatthebettingoddsalready
the mean normaliser is less than 1 for all bookmakers, and captureunderEMH.
| thus we have | no  | evidence supporting |     | the assumption | made |     |     |     |
| ------------ | --- | ------------------- | --- | -------------- | ---- | --- | --- | --- |
bythepowerconversion. However, our proposed FL-GLM underestimates the
The favourite-longshot bias exists to some extent for all probability of draws for all bookmakers, significantly for
bookmakers because the optimal power constant for our fouroutofthefive,asshowninFigure2.Ontheotherhand,
proposed FL-GLM is greater than 1 for all bookmakers on the two existing logistic models do not show a significant
Table 4. Larger optimal power constants imply a stronger draw bias. We hypothesise that this is because the logistic
favourite-longshotbiasbecausethemultiplicativeconversion regression models effectively use separate parameters for
assumes that the favourite-longshot bias does not exist and each outcome and thus can fit betting odds for draws
is equivalent to the proposed FL-GLM when the optimal separately; whereas our proposed FL-GLM uses one global
power constant is 1. Therefore, the optimal power constant parameter β for all outcomes, and cannot adjust for the
values for our proposed FL-GLM can be used to compare weakerfavourite-longshotbiasfordrawoutcomes.
Preparedusingsagej.cls

DISCUSSIONS 11
Discussion for Future Work game outcome for every possible match-up during both
themen’sandwomen’sannualNationalCollegiateAthletic
Future work is needed to alleviate the draw bias that exists
Association(NCAA)basketballtournaments.In2024Sonas
in all bias-adjusted odds-only methods shown on Figure 1
et al. (2024), the format was slightly different, where
and in our proposed FL-GLM shown on Figure 2. We
participants essentially estimated the probabilities of each
hypothesise that an extension of our proposed FL-GLM
team progressing to each stage of the tournament. The
could address this issue. Adjustments for other biases in
submission deadline is before the tournaments begin to
betting odds, such as differences in market participation
Brown and Yang (2019) and match attendance Sˇtrumbelj reflectreal-worlduncertainty.
Our proposed OO-EPC method has been publicly
(2016),alsorequirefuturework.
acknowledged by more than 10 gold medal-winning and
One extension of our FL-GLM is to have two power
more than 100 medal-winning solutions Goto (2023). For
constants. One for the draw outcome and the other for
six iterations, we used the proposed OO-EPC method in
the decisive outcomes. We should return the maximum
our solution, and the results are analysed in this section.
likelihoodestimateofthepowerconstants.Ifourhypothesis
Becauseweperformedadditionaldataprocessingtoremain
that the favourite-longshot bias is weaker in betting odds
consistent with the competition format, we discuss how
for draws than decisive outcomes is true, then the power
our proposed OO-EPC method is practically useful as a
constant for the draw outcome should be smaller than the
component of Kaggle competition solutions, but we cannot
power constant for the decisive outcome in the maximum
state causal relationships between using our proposed OO-
likelihood estimate of power constants. The likelihood
EPC method and Kaggle competition results. Thus, the
functioncanbedefinedas:
analysis is not a formal controlled experiment but rather an
informal analysis of a solution that uses our proposed OO-
X denotes column vectors of betting odds for
decisive
EPCmethodunderreal-worlduncertainty.
decisiveoutcomesofeachgame
Section8testswhetheroursolutionprovidesasignificant
X denotes column vectors of betting odds for the improvement in achieving top 10% finishes. Section 8 tests
draw
whether our solution provides a significant improvement in
drawoutcomeofeachgame
winningmedals.Section8comparesthepredictabilityofthe
β denotes the power constant parameter for decisive men’sandwomen’stournamentgameoutcomes.
decisive
outcomes
Predictive Modelling Competition Results by Percentile
Table5providesthemedalsandpercentilesachievedbyour
β denotes the power constant parameter for the
draw solution for Kaggle’s annual college basketball prediction
drawoutcome
competitions from 2019 to 2025. For each competition
iteration, the table shows our percentile ranking on the
We assume X and X have same ordering
decisive draw leaderboard. We assume the average participant has a
ofgames
uniformprobabilityofplacinganywhereontheleaderboard.
D ={X ,X }
decisive draw Our solution achieved a top 10% finish in 5 out of the 9
Yˆ =Xβdecisive competitionslisted.Theprobabilityofanaverageparticipant
decisive decisive
achieving 5 or more top 10% finishes in 9 independent
Yˆ draw =X d β r d a r w aw attempts is about 0.0009 under a binomial distribution
Yˆ = (cid:2) Yˆ Yˆ (cid:3) hypothesistest.Thisprovidesevidencethatthefrequencyof
decisive draw
top 10% finishes achieved by our solution, which uses our
Y ¯ˆ =
Yˆ
ij proposedOO-EPCmethod,isstatisticallysignificant.
ij (cid:80)n Yˆ Thus, we have evidence that our solution results in top
k=1 ik
10% finishes significantly more frequently than the average
fori=1,2,...,m, j =1,2,...,n
participant,asshowninTable5.
Iteration Result
p(D |{β ,β })= (cid:80)n (cid:80)k Y lnY ¯ˆ denotes 2019Mens NoMedal
decisive draw i=1 j=1 ij ij 2019Womens SilverMedal(95thpercentile)
thelikelihoodfunction.
2021Mens NoMedal
2021Womens SilverMedal(90thpercentile)
Informal Discussion for Predictive Modelling 2022Mens NoMedal
2022Womens GoldMedal(98thpercentile)
Competition Results
2023Combined NoMedal
2024Combined BronzeMedal(91stpercentile)
Kaggleisanonlineplatformthathostspredictivemodelling
2025Combined BronzeMedal(90thpercentile)
competitions and allows participants to share open-source
Table5. ForeachIterationofKaggle’sannualcollege
repositories with a global community. To evaluate our
basketballpredictioncompetition,themedalwewonandour
proposed OO-EPC method under real-world uncertainty, it finalleaderboardpercentilearedisplayedintheResultcolumn.
has been available to the Kaggle community as an open-
source repository Goto (2023) from 2024 onwards, and we
useditinoursolutionsince2019Goto(2025). Predictive Modelling Competition Results by Medal Line
KaggleHowardetal.(2019)hostsanannualcompetition Table 6 provides the success rate for different criteria
where participants submit the estimated probability of each using our solution for Kaggle’s annual college basketball
Preparedusingsagej.cls

12 JournalTitleXX(X)
prediction competitions from 2019 to 2025. We defined Conclusion
our six success criteria to align with the medal thresholds,
We provide a novel foundation for sports forecasting by
because the typical motivation of Kaggle participants is to
proposingtwonovelmethodstoaccuratelyusebettingodds
win medals. We assume that an average participant has a
asabenchmarkforsportsforecastingmodelsunderdifferent
uniformprobabilityofplacinganywhereontheleaderboard,
dataavailabilitysituations.
and for each success criterion, the table shows the average
participantachievingoursuccessrate. We firstly proposed a novel odds-only method for
converting betting odds to probabilities without using
Weperformedtwo-tailedbinomialdistributionhypothesis
historical betting odds, which outperforms the accuracy of
tests at a 0.05 threshold. For the medal and silver medal
existingodds-onlymethodsforthemajorityofbookmakers.
criteria, we have significant evidence against the null
We provide novel propositions to prove that our proposed
hypothesis. For the gold medal criteria, we still have
OO-EPC method converts betting odds to probabilities by
evidenceagainstthenullhypothesis,butitisinsignificant.
aligning with the objectives of bookmakers, and also how
Thus, we have significant evidence that our solution,
bothvariantsoftheexistingShinmethodmakeassumptions
which uses our proposed OO-EPC method, has a superior
that are not supported by what we observe from historical
successrateforwinningbronzeandsilvermedalscompared
bettingodds.
totheaverageparticipant.Althoughevidenceforthesuccess
rateofwinninggoldmedalsisstatisticallyinsignificant,our We secondly proposed a novel generalised linear model
solution still outperforms the success rate of the average for converting betting odds to probabilities using historical
participantforwinninggoldmedals. betting odds for fitting, which outperforms the accuracy of
existinggeneralisedlinearmodels.Wealsousepropertiesof
SuccessCriteria SuccessRate p-valueforAverageParticipant ourproposedFL-GLMtoprovideevidencethattheexisting
Medals 5/9=55.6% 0.0038 odds-onlymethodsmultiplicativeandpowermethodsmake
SilverMedals 3/9=33.3% 0.0229
GoldMedals 1/9=11.1% 0.1225 assumptions that contradict with what we observe from
MedalsforWomen’sincludedIterations 5/6=83.3% 0.0005
SilverMedalsforWomen’sincludedIterations 3/6=50.0% 0.0080 historicalbettingodds.Furthermore,ourproposedFL-GLM
GoldMedalsforWomen’sincludedIterations 1/6=16.7% 0.0867
allows for an interpretable measurement of the favourite-
Table6. ForeachSuccessCriteria,ourSuccessRateis
longshotbias.
displayed.Thecumulativeprobabilityoftheaverageparticipant
achievingsuchasuccessrateorbetterforthegivensuccess
criteriaisdisplayedinthep-valueforAverageParticipant
column.
Declarations
• Authorcontribution:K.G.performedtheexperiments,
wrote the manuscript text, tables and figures. All
Men’s and Women’s Tournament Predictability Compari-
authorsreviewedthemanuscript.
son Table 7 compares the medal-winning log-loss thresh-
• Funding:Thisresearchdidnotreceivefunding.
oldsfrom2019to2022formen’sandwomen’stournaments.
• Conflictofinterest/Competinginterests:Ideclarethat
From 2023 onwards, Kaggle started hosting the annual
the authors have no conflict/competing interests as
competition with the predictions for men’s and women’s
defined by Nature Portfolio, or other interests that
tournaments combined into one competition. The medal-
might be perceived to influence the results and/or
winning log-loss thresholds were lower for the women’s
discussionreportedinthispaper.
tournament games than for the men’s, across all years for
• Data availability: Datasets obtained from Football-
all types of medals. This is consistent with how women’s
Data.co.uk were analysed in this study, and
tournamentgameshavehigherpredictabilitythanmen’s.
are publicly available at the following URL:
As shown in Tables 5 and 6, our solution has led to
https://www.football-data.co.uk/. Datasets obtained
stronger finishes and success rates in competitions that
from Kaggle Competitions were also analysed in
included women’s tournaments. We hypothesise that this is
this study, and are publicly available at the following
caused by less noise on the leaderboard when the women’s
URL:https://www.kaggle.com/competitions
tournament is included, resulting in less clear superior
• Dual publication: results/data/figures in this
performance of our solution compared to the average
manuscript have not been published elsewhere,
participant.
noraretheyunderconsiderationbyanotherpublisher.
• Authorship:correspondingauthorhasreadthejournal
Iteration GoldMedal SilverMedal BronzeMedal
policies and submitted this manuscript in accordance
2019Mens 0.43815 0.45214 0.46116
2019Womens 0.34042 0.36147 0.37425 withthosepolicies.
2021Mens 0.56942 0.58990 0.60065 • Third party material: all of the figures, images and
2021Womens 0.40776 0.43979 0.45302 supplementary material are owned by the authors
2022Mens 0.58480 0.60358 0.61141 and/ornopermissionsarerequired.
2022Womens 0.41333 0.42675 0.43643
Table7. ForeachIterationofKaggle’sannualcollege
basketballpredictioncompetition(2019–2022)beforethe
competitiondesignwaschanged,thelog-lossscorerequiredto References
winGoldMedal,SilverMedal,andBronzeMedalisdisplayed
AngeliniGandDeAngelisL(2019)Efficiencyofonlinefootball
fortheseparatemen’sandwomen’stournamentcompetitions.
betting markets. International Journal of Forecasting 35(2):
712–721.
Preparedusingsagej.cls

| CONCLUSION                                              |     |     |     |     |     |     |     |          |     |     |     | 13  |
| ------------------------------------------------------- | --- | --- | --- | --- | --- | --- | --- | -------- | --- | --- | --- | --- |
| BaxterM(1990)Generalisedlinearmodels,byp.mccullaghandja |     |     |     |     |     |     |     | 109–127. |     |     |     |     |
nelder.pp511.£30.1989.isbn0-412-31760-5(chapmanand McHale I and Morton A (2011) A bradley-terry type model for
hall). TheMathematicalGazette74(469):320–321.
|     |     |     |     |     |     |     |     | forecasting tennis | match results. | International | Journal | of  |
| --- | --- | --- | --- | --- | --- | --- | --- | ------------------ | -------------- | ------------- | ------- | --- |
BayarslanB(2023)Sportsindustryoverview. InnovatıveResearch Forecasting27(2):619–630.
InSportScıences:5–20.
|     |     |     |     |     |     |     |     | Sonas J, Holbrook | R, Howard | A and | Kandru | A   |
| --- | --- | --- | --- | --- | --- | --- | --- | ----------------- | --------- | ----- | ------ | --- |
BrownAandYangF(2019)Thewisdomoflargeandsmallcrowds: (2024) March machine learning mania 2024.
Evidencefromrepeatednaturalexperimentsinsportsbetting. https://kaggle.com/competitions/
InternationalJournalofForecasting35(1):288–296. march-machine-learning-mania-2024. Kaggle.
Buchdahl J (2024) Football-data.co.uk URL https: Sˇtrumbelj E (2014) On determining probability forecasts from
//football-data.co.uk/. FootballData. bettingodds. InternationalJournalofForecasting30(4):934–
| Chernov | Aand | VovkV | (2009)Prediction |     | withexpert | evaluators’ |     | 943. |     |     |     |     |
| ------- | ---- | ----- | ---------------- | --- | ---------- | ----------- | --- | ---- | --- | --- | --- | --- |
Sˇtrumbelj
advice. In: Gavalda` R, Lugosi G, Zeugmann T and Zilles E (2016) A comment on the bias of probabilities
S (eds.) International Conference on Algorithmic Learning derivedfrombettingoddsandtheiruseinmeasuringoutcome
Theory.Springer,pp.8–22. JournalofSportsEconomics17(1):12–26.
uncertainty.
ClarkeS,KovalchikSandIngramM(2017)Adjustingbookmaker’s Sumpter D (2016) Soccermatics: Mathematical Adventures in the
|     |     |     |     | American | Journal | of  | Sports | BeautifulGame. |     |     |     |     |
| --- | --- | --- | --- | -------- | ------- | --- | ------ | -------------- | --- | --- | --- | --- |
odds to allow for overround. BloomsburySigma. ISBN9781472924148.
Science5(6). Wunderlich F and Memmert D (2018) The betting odds rating
Clauset A, Shalizi CR and Newman ME (2009) Power-law system: Using soccer forecasts to forecast soccer. PloS one
| distributionsinempiricaldata. |     |     |     | SIAMreview51(4):661–703. |     |     |     | 13(6):e0198668. |     |     |     |     |
| ----------------------------- | --- | --- | --- | ------------------------ | --- | --- | --- | --------------- | --- | --- | --- | --- |
Constantinou A and Fenton N (2017) Towards smart-data: WunderlichFandMemmertD(2020)Arebettingreturnsauseful
Improving predictive accuracy in long-term football team measure of accuracy in (sports) forecasting? International
performance. Knowledge-BasedSystems124:93–104. JournalofForecasting36(2):713–722.
daCostaIB,MarinhoLBandPiresCES(2022)Forecastingfootball
resultsandexploitingbettingmarkets:Thecaseof“bothteams
toscore”.InternationalJournalofForecasting38(3):895–909.
EloAE(1967)Theproposeduscfratingsystem,itsdevelopment,
| theory,andapplications. |        |          | Chesslife22(8):242–247. |      |            |               |     |     |     |     |     |     |
| ----------------------- | ------ | -------- | ----------------------- | ---- | ---------- | ------------- | --- | --- | --- | --- | --- | --- |
| Goto K                  | (2023) | Gambling |                         | Odds | To Outcome | probabilities |     |     |     |     |     |     |
https://github.
| Conversion |     | (goto conversion). |     |     | URL |     |     |     |     |     |     |     |
| ---------- | --- | ------------------ | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
com/gotoConversion/goto_conversion.
| Goto K                                  | (2025) | Applying | goto | conversion | to  | kaggle’s     | annual |     |     |     |     |     |
| --------------------------------------- | ------ | -------- | ---- | ---------- | --- | ------------ | ------ | --- | --- | --- | --- | --- |
| basketballoutcomepredictioncompetition. |        |          |      |            |     | https://www. |        |     |     |     |     |     |
kaggle.com/kaito510.
| Griffith | RM (1949)                                    | Odds | adjustments |     | by american | horse-race |     |     |     |     |     |     |
| -------- | -------------------------------------------- | ---- | ----------- | --- | ----------- | ---------- | --- | --- | --- | --- | --- | --- |
| bettors. | TheAmericanJournalofPsychology62(2):290–294. |      |             |     |             |            |     |     |     |     |     |     |
| Hodges   | SD, Tompkins                                 |      | RG          | and | Ziemba WT   | (2003)     | The |     |     |     |     |     |
favorite/long-shotbiasinS&P500andFTSE100indexfutures
| options:thereturntobetsandthecostofinsurance. |       |                                  |         |         |                | SSRN. |        |     |     |     |     |     |
| --------------------------------------------- | ----- | -------------------------------- | ------- | ------- | -------------- | ----- | ------ | --- | --- | --- | --- | --- |
| Howard                                        | A,    | Notaro                           | D,      | Schmidt | E, Sonas       | J,    | Raulli |     |     |     |     |     |
| J,                                            | Ahn   | R, Martin                        |         | T and   | Cukierski      | W     | (2019) |     |     |     |     |     |
| Google                                        | cloud |                                  | & ncaa® |         | ml competition |       | 2019-  |     |     |     |     |     |
| women’s.                                      |       | https://kaggle.com/competitions/ |         |         |                |       |        |     |     |     |     |     |
womens-machine-learning-competition-2019.
Kaggle.
|                                    | Sˇourek |     | Zˇelezny` |     |                      |     |         |     |     |     |     |     |
| ---------------------------------- | ------- | --- | --------- | --- | -------------------- | --- | ------- | --- | --- | --- | --- | --- |
| Huba´cˇek                          | O,      | G   | and       |     | F (2019) Exploiting  |     | sports- |     |     |     |     |     |
| bettingmarketusingmachinelearning. |         |     |           |     | InternationalJournal |     |         |     |     |     |     |     |
ofForecasting35(2):783–796.
| Kizildemir | M, Akin   | E     | and Alkan | A (2025)    | A family   | of      | solutions |     |     |     |     |     |
| ---------- | --------- | ----- | --------- | ----------- | ---------- | ------- | --------- | --- | --- | --- | --- | --- |
| related    | to shin’s | model | for       | probability | forecasts. | Journal |           | of  |     |     |     |     |
QuantitativeAnalysisinSports.
| Leitner | C, Zeileis | A   | and Hornik | K   | (2010) Forecasting |     | sports |     |     |     |     |     |
| ------- | ---------- | --- | ---------- | --- | ------------------ | --- | ------ | --- | --- | --- | --- | --- |
tournamentsbyratingsof(prob)abilities:Acomparisonforthe
| euro | 2008. | International |     | Journal | of Forecasting | 26(3): | 471– |     |     |     |     |     |
| ---- | ----- | ------------- | --- | ------- | -------------- | ------ | ---- | --- | --- | --- | --- | --- |
481.
| Malkiel | BG (1989) | Efficient |     | market | hypothesis. | In: Eatwell |     | J,  |     |     |     |     |
| ------- | --------- | --------- | --- | ------ | ----------- | ----------- | --- | --- | --- | --- | --- | --- |
MilgateMandNewmanP(eds.)Finance.Springer,pp.127–
134.
McCullaghP(1980)Regressionmodelsforordinaldata.Journalof
theRoyalStatisticalSociety:SeriesB(Methodological)42(2):
Preparedusingsagej.cls
