Returns on Complex Bets:
Evidence From Asian Handicap Betting on Soccer
Tadgh Hegarty* Karl Whelan†
November2023
Abstract
TheAsianHandicapisawaytobetonsoccermatcheswherepayoutsdependonanadjustment
tothescorethatfavorstheweakerteam.Thesebetscancanfeaturethepossibilityofallorhalfthe
betbeingrefundedandthismakesthecalculationoftheirexpectedreturnmorecomplexthanfor
traditional betting on a home win, away win or draw. We show that bettors systematically lose
moremoneyonAsianHandicapbetswhererefundsarenotpossiblethanwhenitispossibleto
obtainahalfrefund. Wealsoshowthatbetswiththepossibilityofafullrefundhavethelowest
loss rates. We demonstrate that this pattern of differences in loss rates across bets is predictable
basedontheoddsquoted. Thispatterncouldrepresentpreferences,withgamblersdislikingbets
featuringpotentialrefunds,butwearguetheevidencepointsmoretowardsgamblersincorrectly
calculatingexpectedlossrates.
Keywords: BettingMarkets,AsianHandicap,PricingComplexity
JELClassification: G13,G41,L83
*tadgh.hegarty@ucdconnect.ie.
†karl.whelan@ucd.ie. Correspondingauthor. ThankstobothChristianBaierandJosephBuchdahlforcompilingthe
datasetsandforassistancewithinformationaboutthedata.

2
1. Introduction
Sports betting markets offer a convenient example for considering how markets price assets with
state-contingent payoffs. The amounts of money at stake are often large, the number of potential
outcomes for bets is limited and data on both pre-event odds and the subsequent payoffs are easily
available. As with the literature on pricing financial assets, various studies have found examples
of where the pricing of bets is inconsistent with their apparent fundamental value. For example,
the well-known pattern of favorite-longshot bias—meaning bets on favorites lose less than bets on
longshots—hasbeennotedinvariousstudieseversinceGriffith(1949).1 Butotherbiaseshavebeen
detected. Forexample,Cashmoreetal(2022)reportthatbettingoddsonhorseracingsystematically
understatetheprobabilityofsuccessoffemalejockeys.
In this paper, we report an interesting pattern from a sports betting market that has emerged in
recentyears—theAsianHandicapmarketforbettingonsoccer.2 OriginallypopularinAsia,thistype
of betting has become more prominent around the world over the past 20 years. Unlike traditional
soccerbettingwherebetsaremadeonwhetherateamwillwin,loseordraw,thepayoutsfromAsian
Handicap bets depend on an adjustment of the match result that applies a deduction (known as a
handicap) to the goals total of the team considered more likely to win. For example, if Manchester
CityplayEvertonathomeandtheAsianHandicapisquotedat-2(meaningatwogoaldeductionis
appliedtoCity’sscore)thenabetonEvertonwouldpayouteveniftheylostthegamebyonegoal.
If the result precisely matches the handicap (in the above example, City beat Everton by two goals)
then all bets are refunded. If the handicap is -1.5, then one or other of the bets wins and refunds
do not occur. The market also offers bets where money is split equally between bets with possible
refunds and bets without, so a refund of half the money is possible. One reason this type of betting
is popular is that it generally takes takes away the option of betting on a draw, which tends to be
unpopular in normal betting markets, perhaps because some people prefer the idea of backing one
oftheteamsinsteadofhopingneitherteamwins.3
There are a number of reasons why it is interesting to examine the pricing of Asian Handicap
bets. Most of the volume in this market is placed with specialist online bookmakers who have low
profit margins per bet and offset this by taking high betting volumes. This market’s low margins
havemadeitparticularlyattractiveforprofessionalgamblersandbettingsyndicates. Theseso-called
“sharp”bookmakersaregenerallyhappytotakebetsfromwell-informedbettorsandusethesebets
to adjusttheir odds. In contrast, traditional “high street”bookmakers tend todiscourage (and even
1SnowbergandWolfers(2008)surveytheliteraturerecordingthisbiasinpari-mutuelracetrackbetting. Forrestand
McHaledocumentthesameeffectforbettingontennis.
2ThetermAsianhandicapwascoinedbyjournalistJosephSaumarezSmithintheearly2000swhenhewasaskedto
giveanEnglishtranslationtodescribeanewtypeofbettinghehadencounteredwhilevisitingIndonesia.
3Forexample,O¨ttingetal(2023)showthat,forin-matchbetting,evenwhendrawsarethemostlikelyoutcomethey
stillattractonlyaminorityofbets.

3
ban)informedbettorswhotheythinkmaybeabletomakeprofits.4
A market in which money is wagered by well-informed gamblers seems more likely to set odds
thatfullyreflectthevalueofbets. However,AsianHandicapbetsaremorecomplexthantraditional
bets on soccer for a number of reasons. They have three possible outcomes (win, lose or refund)
whereastraditionalbetshavetwo. Also,theyrequirebettorstoassessthelikelygoaldifferenceinthe
match rather than just the probabilities of a home win, away win or draw. We illustrate this greater
complexitybyshowingthatcalculatingtheexpectedreturnfrombettingonamatchismorecomplex
forAsianhandicapbetsinvolvingrefundsthanfortraditionalwin/losebets. Thereistheoreticaland
empiricalresearchthatpointstothedifficultiesthatpeoplehavemakinggooddecisionswhenfaced
with complexity in the pricing of products.5 This provides a possible counter-argument for Asian
Handicapbetsbeingefficientlypriced.
Using two large datasets of betting odds and outcomes for European soccer matches, we docu-
ment that average loss rates differ systematically across the four different types of Asian Handicap
bets(withhandicapsthatareaninteger,orincludeaquartergoal,halfgoal,three-quartersgoal). Bet-
tors systematically lose more money on the type of Asian Handicap bets with no refunds than they
dowhentheycanobtainahalfrefundandbetswiththeoptionofafullrefundhavethelowestloss
rates. We demonstrate this finding with two large datasets. The first dataset contains information
onaverageAsianHandicapoddsacrossbookmakersforonespecificvalueofthehandicapforeach
matchwhiletheseconddatasetcontainsmultiplesimultaneoushandicapsandoddsforeachmatch
from the same bookmaker. We present a method for estimating the ex ante expected loss on bets
and show that these measures accurately predict the realized disparity in loss rates across the bet
types. Inotherwords,thevariationinlossratesacrossbettypesispredictablebasedoninformation
availablebeforematchesareplayed.
The difference in loss rates stems from the average odds being the same across different types
of bets, whether they offer the possibility of a refund or not. Because refunds don’t involve losses,
equatingexpectedreturnsacrossbettypeswouldinvolveofferinglowerwinningoddsforbetswith
potential refunds. However, we show that bookmakers do not do this. So why haven’t bettors re-
acted to the differences in loss rates across handicap types by refusing to wager on bet types with
higherlossratesuntiltheiroddsareimproved? Onepossibleexplanationisthatbettorshaveapref-
erence for a definite outcome and thus need less incentive to place bets without a refund. By this
mechanism,theoddssetbybookmakersreflectthepreferencesofbettors. Alternatively,bettorsmay
beincorrectlyusingthetraditionalcalculationoftheexpectedlossrateonabet,basedonthe“over-
round”or“vig”—thesumoftheinversesofthepotentialpayoutodds—tocalculatetheexpectedloss
4Davies(2022)documentsthepracticesofcustomerprofilingandstakerestrictionsbyretailEuropeanbookmakers.
5See Carlin (2009) for a theoretical argument. Kalayci (2015) provides experimental evidence. Papers on difficulties
that people face making in valuing products due to pricing complexity include Agarwal, Ben-David and Yao (2015) on
mortgages,McElvaney,LunnandMcGowan(2018)oncarfinanceandLunnandBohacek(2017)onelectricitypricing.

4
forbetsinvolvingrefunds. Thisapproachwouldover-statetheexpectedlossratesforbetsfeaturing
potentialrefunds. Wearguethatthissecondexplanationisthemorelikelyone.
Thepaperisstructuredasfollows. Section2describeshowAsianHandicapbettingworks. Sec-
tions 3 and 4 present our findings for the two different data sets. Section 5 shows the variation in
lossratesacrossbettypesispredictablebasedonthebettingoddsoffered. Section6discussesexpla-
nations for our findings. Section 7 shows that, once bookmakers’ profit margins are taken as given,
Asian Handicap odds are efficient and do not exhibit the favorite-longshot bias that is evident for
betsonwhetherasoccermatchendswithahomewin,awaywinordraw. Section8concludes.
2. How Asian Handicap Betting Works
The Asian Handicap market features bets with handicaps that change in increments of 0.25 goals.
Obviously, teams can’t score a quarter of a goal, so bets at quarter-goal handicaps are actually “hy-
brids” in which money is split between bets at other handicaps. We will explain how this type of
bettingworksbyillustratingthecaseinwhichastrongerteamhasfourdifferentpossiblehandicaps
applied to it—0.75, 1, 1.25 and 1.5. The market quotes decimal odds, so odds of O on the strong
S
team mean this is the full payout on a successful bet inclusive of the original $1 stake. We denote
oddsonthebetontheweakteamasO .
W
ConsiderfirstthecaseinwhichtheAsianhandicapis1.5. Inthiscase,thereareonlytwopossible
outcomes:
• The stronger team wins by 2 or more. In this case, the bet on the stronger team pays out O
S
andthebetonweakerteamlosesinfull.
• The stronger fails to win by 2 or more. In this case, the bet on the weaker team pays out O
W
andthebetonstrongerteamlosesinfull.
ForthecaseinwhichtheAsianhandicapis1,therearethreepossibleoutcomes
• The stronger team wins by 2 or more. In this case, the bet on the stronger team pays out O
S
andthebetonweakerteamlosesinfull.
• Thestrongerteamwinsby1. Inthiscase,betsonbothteamsarerefunded.
• The stronger team fails to win. In this case, the bet on the weaker team pays out O and the
W
betonstrongerteamlosesinfull.
BetswithanAsianhandicapof1.25placehalfthemoneyonabetwithahandicapof1andtheother
halfonabetwithahandicapof1.5. Here,therearethreepossibleoutcomes:

5
• The stronger team wins by 2 or more. In this case, both halves of the bet on the stronger team
aresuccessfulandthereisapayoutO whilethebetintheweakerteamlosesinfull.
S
• Thestrongerteamwinsby1. Inthiscase, thehalf-betonthestrongerteamwiththehandicap
of1.5losesandthehalf-betontheweakerteamwins
OW.
Thehalfbetsonbothteamswiththe
2
handicapofonearerefunded.
• The stronger team fails to win. In this case the bet on the stronger team is lost and the bet on
theweakerteampaysoutO .
W
ThefinalexampleisanAsianhandicapis0.75. Thisputshalfthemoneyonabetwithahandicapof
1andtheotherhalfonabetwithahandicapof0.5. Thereareagainthreepossibleoutcomes
• The stronger team wins by 2 or more. In this case, both halves of the bet on the stronger team
aresuccessfulandthereisafullpayoutO whilethebetontheweakerteamlosesinfull.
S
• Thestrongerteamwinsby1. Inthiscase, thehalf-betonthestrongerteamwiththehandicap
of 1 gives a refund and the half-bet on the stronger team at 0.5 pays out
OS.
The half bets on
2
weakerteamat1givesarefundandthehalfbetonthestrongerteamat0.5loses.
• The stronger team fails to win. In this case, the bet on the stronger team is lost and the bet on
theweakerteampaysoutO .
W
AllbetsintheAsianHandicapmarketworkinasimilarfashiontothesefourcases,withhandicaps
thatareeitherintegersorelsenumbersendingin.25,.5or.75.
It is worth emphasizing that, despite some obvious similarities, the Asian Handicap market dif-
fers from spread betting markets on US sports along a couple of dimensions that are important for
thequestionweareexamining. First,refunds(or“pushes”astheyaresometimescalledinUSsports
betting) rarely occur for bets on high scoring US sports such as basketball and American football
becausethechanceofanyspecificnumericscoredifferencebeingtheoutcomeislow. Incontrast,be-
causesoccerisalow-scoringsport,refundsarecommoninAsianHandicapbetting. Inourdatasets,
refundsoccurabout28percentofthetimeforthosebetswhererefundsarepossible.
Second, spread bets offered on high scoring sports are generally set to equate the odds for each
sideofthebet. ThisisnotthecasewithAsianHandicapbets,forseveralreasons. Handicapsareonly
set in quarter-goal increments and these will rarely correspond precisely to the market’s expected
goal difference. This means bettors will generally think a bet on one of the teams in a match is
morelikelytowinthantheother,whichwillbereflectedindifferingodds. Themechanismofodds
adjustment also tends to differ between these markets. With US spread bets, bookmakers normally
reacttonewinformationbyadjustingthehandicapwhileleavingtheoddsfixed. However,because

6
soccerislowscoringandtheAsianHandicapissettothenearestquarterofagoal,AsianHandicap
bookmakersnormallyadjusttheoddsandleavethehandicapfixed.
Finally, the hybrid quarter-point handicap bets have the feature that one side of the bet earns a
profit in two of the three possible outcomes while the other side only makes a profit in one of the
three outcomes. For both sides of such bets to be equally attractive, the expected payouts must be
the same. This compensation can occur via bets that only make a profit in one outcome tending to
haveahigherprobabilityofafullpayoutandsothisalsocontributestoopposingsidesofbetshaving
differentchancesofsuccess.
3. The Football-Data Dataset
Our first dataset comes from www.football-data.co.uk, a website maintained by gambling expert
and author, Joseph Buchdahl. The dataset has information on outcomes and odds for Asian Hand-
icap betting markets for 84,230 matches spanning the 2011/12 to 2021/22 seasons for 22 prominent
leagues of European soccer across 11 different nations as described in Table 1. Our data on betting
oddsaretheaverageclosingodds(postedjustbeforekickoff)acrossthevariousonlinebookmakers
surveyedbyBuchdahl.6 ForAsianHandicapbetting,itispossibletofinddifferenthandicapsquoted
for the same match but this source lists only one handicap, generally the one that is offered by the
mostbookmakers,anditreportstheaverageoddsassociatedwiththathandicap.7
Table2presentsourmainfinding. Itreportstheaveragerealizedlossratethatwouldbeobtained
frombettinganequalamountonallbetsoffered,sortedbywhetherthehandicapendsinaninteger
orwith.25,or.5or.75. Thetableshowsaveragelossratesof4.16%forbetswithhalfgoalhandicaps,
loss rates of 3.61% and 3.57% respectively for the hybrid bets with handicaps ending in .25 and .75
andaloweraveragelossrateof3.24%forbetswithintegerhandicaps. Theselossesreflectvariations
inbookmakers’margins(alsocalledcommissionor“vig”)butwenotethatthenumbershererepre-
sent realised ex post loss rates, whereas margins or “vig” are typically calculated using the ex ante
odds(wewillreturntoexanteexpectedlosscalculationsinSection5).
Thesecondrowofthetablereportstheaveragedecimaloddsofferedforeachtypeofbet. These
are all just over 1.92. The similarity of the average odds accounts for the differences in loss rates.
Oddsof1.92meanwhenbothsidesofthebetgamble$1andoneofthemwins,thebookmakerspays
out$1.92ofthe$2dollarsthathavebeenstaked,implyinganaveragelossrateof4%. Thisexplains
the average loss rate for bets with half goal handicaps because they have no refunds. For bets with
integer handicaps, there is the possibility of earning a full refunds, which reduces the average loss
6From the 2019/2020 season onwards, the odds data come from the sample of providers available at
www.oddsportal.com.Forpreviousseasons,thesamplewasmadeupofthoseproviderslistedonwww.betbrain.com.
7Inpersonalcommunication,thecompilerofthedataset,JosephBuchdahlinformedus“TheoneIselectisacombina-
tionoftwomethods... closestto50-50andwiththemostcontributingbookmakers. Usuallybothcriteriaapplytogether,
butsometimesifthelinewiththemostbookmakersisfarfrom50-50,Iwillchoosetheoneclosestto50-50.”

7
rate. For the hybrid bets with handicaps ending in .25 and .75, obtaining half-refunds reduce loss
ratesbutnotasmuch.
Unsurprisingly, given the large sample sizes, these differences are statistically significant. Table
3 reports t tests for equality of means and shows that the differences in average loss rates across
handicaptypearehighlystatisticallysignificantwhileTable4reportstheresultsfromaregressionof
the average realized loss for each match on dummies for handicap type. Specifically, we estimated
thefollowingspecification
|     |           |     | 22       | 11        | 4         |                    |     |
| --- | --------- | --- | -------- | --------- | --------- | ------------------ | --- |
|     |           |     | (cid:88) | (cid:88)  | (cid:88)  |                    |     |
|     | R i,j,k,q | = α | 1 +      | α j L j + | α k S k + | δ q H q +u i,j,k,q | (1) |
|     |           |     | i=2      | k=2       | q=2       |                    |     |
where R represents the average loss rate from betting the same amount on each team in game
i,j,k,q
i from league j during season k with handicap type q. The base case corresponding to the intercept
is a bet on an integer handicap in the Belgium Pro league in the 2011/2012 season.8 The significant
coefficients on the handicap type show that the results for means reported in Table 2 are not driven
bycompositionbiasrelatingtovariationsinlossratesacrossleaguesorseasons.
Table 5 shows that the pattern reported here has been stable over time. For each season, the
integerhandicapbetshavehadthelowestlossratesandbetswithhalfgoalhandicapshavehadthe
highestlossrate.
Table1: Descriptionofthe22footballleaguesincludedintheprimarydataset
| Nation      | NumberofDivisions |     |     |                                                 | Division(s)        |     |     |
| ----------- | ----------------- | --- | --- | ----------------------------------------------- | ------------------ | --- | --- |
| England     |                   | 5   |     | PremierLeague,Championship,League1&2,Conference |                    |     |     |
| Scotland    |                   | 4   |     | PremierLeague,Championship,League1&2            |                    |     |     |
| Germany     |                   | 2   |     |                                                 | Bundesliga1&2      |     |     |
| Spain       |                   | 2   |     |                                                 | LaLiga1&2          |     |     |
| Italy       |                   | 2   |     |                                                 | SerieA&B           |     |     |
| France      |                   | 2   |     |                                                 | Ligue1&2           |     |     |
| Belgium     |                   | 1   |     |                                                 | FirstDivisionA     |     |     |
| Greece      |                   | 1   |     |                                                 | SuperLeagueGreece1 |     |     |
| Netherlands |                   | 1   |     |                                                 | Eredivisie         |     |     |
| Portugal    |                   | 1   |     |                                                 | PrimeiraLiga       |     |     |
| Turkey      |                   | 1   |     |                                                 | SuperLig           |     |     |
8Oftenintheempiricalliteratureonsportsbetting,regressionsofthisformincludemultiplebetsforeachmatchand
thecorrelationsbetweenerrorsinthesamematchrequireclusteringatthematchlevel. Inthiscase,however,eachmatch
onlyappearsonceintheregression.

8
Table2: Averagelossesratefromplacinganequalamountonallbets,byAsianHandicaptype
HandicapType
|     |          | Integer | Ending.25 | Ending.5 | Ending.75 |     |     |
| --- | -------- | ------- | --------- | -------- | --------- | --- | --- |
|     |          | Mean    | Mean      | Mean     | Mean      |     |     |
|     | LossRate | 0.0324  | 0.0361    | 0.0416   | 0.0357    |     |     |
|     | Odds     | 1.9240  | 1.9241    | 1.9226   | 1.9231    |     |     |
|     | Matches  | 23,730  | 29,250    | 20,762   | 10,488    |     |     |
Table3: t-testsforequalityofaveragelossesfromplacinganequalamountonallbets
| NullHypothesis |     |     |     | MeanDifference |     | StandardError | p-value |
| -------------- | --- | --- | --- | -------------- | --- | ------------- | ------- |
DifferenceinmeanlossbetweenIntegerhcpand.25hcpequalszero -0.0037 (0.0005) 0.0000
DifferenceinmeanlossbetweenIntegerhcpand.5hcpequalszero -0.0093 (0.0006) 0.0000
DifferenceinmeanlossbetweenIntegerhcpand.75hcpequalszero -0.0033 (0.0007) 0.0000
Differenceinmeanlossbetween.25hcpand.5hcpequalszero -0.0056 (0.0005) 0.0000
Differenceinmeanlossbetween.25hcpand.75hcpequalszero 0.0004 (0.0006) 0.5170
Differenceinmeanlossbetween.5hcpand.75hcpequalszero 0.0059 (0.0007) 0.0000
Table4: Regressionofaveragelossesfromplacinganequalamountonallbetsondummiesfor
AsianHandicapbettype(robuststandarderrors)
(1)
ExPostLoss
|     | Ending.25 | 0.00327∗∗∗ |     |     | (0.000539) |     |     |
| --- | --------- | ---------- | --- | --- | ---------- | --- | --- |
|     | Ending.5  | 0.00899∗∗∗ |     |     | (0.000599) |     |     |
0.00307∗∗∗
|     | Ending.75 |        |     |     | (0.000652) |     |     |
| --- | --------- | ------ | --- | --- | ---------- | --- | --- |
|     | N         | 84,230 |     |     |            |     |     |
R2
0.009
Standarderrorsinparentheses.Leagueandseasondummiesincluded.
∗p<0.05,∗∗p<0.01,∗∗∗p<0.001
BasecaseisabetonanintegerhandicapintheBelgiumProleagueinthe2011/2012season.

9
Table5: Averagelossesfromplacinganequalamountonallbets,byseasonandAsianHandicap
type
HandicapType
| Season  | Integer | Ending.25 | Ending.5 | Ending.75 |
| ------- | ------- | --------- | -------- | --------- |
|         | Mean    | Mean      | Mean     | Mean      |
| 2011    | 0.0349  | 0.0330    | 0.0427   | 0.0356    |
| 2012    | 0.0315  | 0.0318    | 0.0344   | 0.0315    |
| 2013    | 0.0329  | 0.0353    | 0.0405   | 0.0376    |
| 2014    | 0.0347  | 0.0367    | 0.0433   | 0.0366    |
| 2015    | 0.0338  | 0.0411    | 0.0460   | 0.0398    |
| 2016    | 0.0347  | 0.0367    | 0.0433   | 0.0366    |
| 2017    | 0.0294  | 0.0380    | 0.0405   | 0.0355    |
| 2018    | 0.0342  | 0.0403    | 0.0430   | 0.0368    |
| 2019    | 0.0286  | 0.0343    | 0.0419   | 0.0352    |
| 2020    | 0.0296  | 0.0343    | 0.0381   | 0.0363    |
| 2021    | 0.0291  | 0.0344    | 0.0410   | 0.0353    |
| Matches | 23,730  | 29,250    | 20,762   | 10,488    |
Seasonsaredenotedbythestartyear.
Forexample,the2011/2012seasonisdenotedby2011.

10
4. Pinnacle Dataset
Our first dataset reports only one value of the handicap and its accompanying set of average odds
foreachmatch. Onepossibleweaknessofthisapproachisthattherecouldbesomeotherfactorun-
derlying the correlation between average loss rates and bet type. For example, what if bookmakers
tended to offer integer handicaps on games that would have lower average loss rates anyway? For
example, margins tend to be lower for matches that generate higher volumes. The English Premier
LeaguedummyintheregressionreportedinTable4isnegativebecausebookmakerssetlowermar-
ginsforthisleague,beingwillingtotradeoffaloweraverageprofitperbetforahighertotalprofit.
Whatifbookmakerstendedtosetintegerhandicaps—whichareprobablyeasiertounderstand—for
gamesinwhichtherewasgreaterinterestamongbettors? Thiscouldpossiblyexplainourprevious
findings.
To address this issue, we obtained a large dataset of match results and Asian Handicap odds
offeredbyPinnacle,aleading“sharp”bookmakerthatofferslowmarginsonawiderangeofAsian
Handicap bets.9 This dataset allows us to observe the odds set by Pinnacle for a range of different
valuesofthehandicapthatareofferedsimultaneouslyonthesamematches. Forexample,wecould
takeaspecificmatch,sayBayernMunichversusBorussiaDortmund,andseefourdifferentpossible
handicapswithadifferentsetofoddsforeachhandicap. Anydifferencesthatweseeacrosshandicap
types in this case could not be explained by differences in the characteristics of the match being
betted on. This dataset spans the period 31st August 2016 to 25th April 2022 and covers matches in
allEuropeanprofessionalsoccerleagues.
ToexaminehowPinnaclepricedbetswithdifferenthandicaps,weconstructedtwosub-samples.
Thefirstsub-sample,consistsof43,235matchesforwhichPinnaclesimultaneouslyofferedhandicaps
of0.25,0,-0.25and-0.5,sothatthefirstthreeofthesehandicapsfeaturedrefundsifthematchended
in a draw. The second sub-sample consists of 24,138 matches for which Pinnacle simultaneously
offered handicaps of size 0.75, 1, 1.25 and 1.5, so that the first three of these handicaps featured
refunds if the match ended with the stronger team winning by one. Of these matches, 17,288 had
handicapsthatsubtractedfromthehometeam’sscoreand6,850hadhandicapsthatsubtractedfrom
theawayteam’sscore.
Table 6 confirms the main finding from our previous dataset. Across the same set of matches,
bets placed with Pinnacle on integer handicaps have the lowest loss rates and bets on the half goal
handicapshavethehighestlossrates,withthedifferencebeingabitlargerinthiscase. Forbothsub-
samples, thedifference inloss ratesbetween halfgoal handicapbets andthe integerhandicap were
about1.8%or1.9%,whichisalargerdifferencesthanrecordedforourpreviousdataset. Theresults
forthehybridhandicapbetsalsodifferabitfromourpreviousdatasetbecausethelossratesonthese
two bets differ by more than they did in the Football-Data dataset but they still, as predicted, fall
9ThisdatasetwasprovidedbyChristianBaierofhttps://bettingiscool.com.

11
betweenthelossratesforhalf-goalandfullgoalhandicaps. Tables7and8confirmsthesignificance
of these differences using the the same regression specification as equation 1. The base category
here is a bet on the zero handicap in the Albanian Superliga in 2016. Note that, unlike the previous
regression, in which each match only appears once, this dataset has each match appearing as four
separateobservations. Giventheclearcorrelationbetweenerrorsforindividualmatches,wecluster
thestandarderrorsatthematchlevel.
Table6: AveragelossesfromplacinganequalamountonallbetsforvariousPinnacleAsian
Handicapswithdifferenthandicapswhenallareofferedsimultaneously
|     | AverageLoss | N   |
| --- | ----------- | --- |
MatcheswithHandicaps
Plus0.25toMinus0.50
| HandicapPlus0.25  | 0.0426 | 43,235 |
| ----------------- | ------ | ------ |
| Handicap0         | 0.0297 | 43,235 |
| HandicapMinus0.25 | 0.0353 | 43,235 |
| HandicapMinus0.50 | 0.0486 | 43,235 |
MatcheswithHandicaps
From0.75to1.5
| Handicap0.75 | 0.0400 | 24,138 |
| ------------ | ------ | ------ |
| Handicap1    | 0.0298 | 24,138 |
| Handicap1.25 | 0.0363 | 24,138 |
| Handicap1.5  | 0.0476 | 24,138 |

12
Table7: RegressionofaveragelossesfromplacinganequalamountonallbetsonAsianHandicap
bettypedummies:
FirstPinnaclesample(standarderrorsclusteredatmatchlevel)
Lossrate
| Handicapplus0.25  | 0.0056*** | (0.0007) |
| ----------------- | --------- | -------- |
| Handicapminus0.25 | 0.0129*** | (0.0007) |
| Handicapminus0.5  | 0.0189*** | (0.0014) |
| Matches           | 43,235    |          |
| Observations      | 172,940   |          |
Standarderrorsinparenthesesareclusteredatthematchlevel.
*p<0.05,**p<0.01,***p<0.001
Specificationalsoincludesyearandleaguedummies.
Basebetisonthe0handicapintheAlbanianSuperliga2016.
Table8: RegressionofaveragelossesfromplacinganequalamountonallbetsonAsianHandicap
bettypedummies:
SecondPinnaclesample(standarderrorsclusteredatmatchlevel)
Lossrate
| Handicapminus0.75 | 0.0140*** | (0.0009) |
| ----------------- | --------- | -------- |
| Handicapminus1.25 | 0.0042*** | (0.0010) |
| Handicapminus1.5  | 0.0152*** | (0.0020) |
| Matches           | 24,138    |          |
| Observations      | 96,552    |          |
Standarderrorsinparenthesesareclusteredatthematchlevel.
*p<0.05,**p<0.01,***p<0.001
Specificationalsoincludesyearandleaguedummies.
Basebetisontheminus1handicapintheAlbanianSuperliga2016.

13
5. Are Loss Rate Patterns Predictable?
Ourresultsshowthataveragelossratesvaryacrosshandicaptypes. Here, weshowthatthisvaria-
tion in losses is predictable from the information available to the bettor. We first describe the tradi-
tionalmethodforassessingtheexpectedlossratesthatwillbeincurredbybettorsandthenpresent
an approach developed in Hegarty and Whelan (2023a) for estimating the expected loss rate when
refunds are possible. We show that these ex ante expected loss rates explain the patterns we have
reported.
5.1. Calculatingexpectedlosses
Consider the case in which the Asian handicap is 1.5. In this case, either the bet on the stronger
team wins O or the bet on the weaker team wins O . Refunds do not occur. With two odds and
S W
twooutcomes,wecanusethefollowingstandardmethodtoestimatetheprobabilitiesofeachteam
winningandtheexpectedaveragelossrateforthebets. Wecalculatetheexpectedlossfrombetting
on a maatch by assuming that the expected return will be the same for bets placed on both teams.
Bookmakers make profits on average and have to cover costs, so the expected payout on a $1 bet
must be equal to some value µ < 1. In other words, our calculations of expected returns are based
ontheassumption
P O = P O = µ (2)
S S W W
Two quick observations on this assumption. First, this assumption will not hold if bookmakers set
odds so returns on one side of bets are systematically different from those on the other side. For
example,favorite-longshotbiashasbeenwidelydocumentedintheliteratureonfixed-oddsbetting
and, as we describe below in Section 7, there a strong favorite-longshot bias pattern for bets on
home, away or draw outcomes in the Football-Data dataset used here. However, we show that
this bias does not apply to Asian Handicap betting: There is no statistically significant pattern of
differences in returns for bets by odds. So, equation 2 appears to provide a good description of
this dataset. Second, this this assumption about equal returns for both sides of bets does not make
any assumptions about the quantities being taken by bookmakers, e.g. it does not assume “book
balancing”orotherstrategiestomanagerisk.
Equation 2 can be combined with the condition that the probabilities sum to one to provide 3
linear equations for each sporting event that can be solved to obtain a unique set of 2 probabilities
andanexpectedpayoutµ. Specifically,µisestimatedas
1
µ = (3)
1 + 1
OS OW
andtheso-called“normalized”probabilitiescanthenbecalculateddirectlyfromequation2. Theex-
pectedpayoutisdeterminedbythesumoftheinversesoftheodds. Thissum,knowninbookmaking

14
asthe“overround”or“vig”,iscommonlyusedbygamblerstoestimatethegrossprofitmarginbeing
takenbybookmakers. Indeed,therearemany“overroundcalculators”ontheinternet,designedfor
peopletopluginoddsandquicklycalculatethebookmaker’smarginonamatch.
NowconsiderthecasewheretheAsianhandicapis1. Inthiscase,wewanttocalculateprobabil-
itiesforthreedifferentoutcomes
P =
| S2 Probabilitythestrongerteamwinsby2ormore |     | (4) |
| ------------------------------------------ | --- | --- |
P =
| S1 Probabilitythestrongerteamwinsby1 |     | (5) |
| ------------------------------------ | --- | --- |
P =
| W Probabilityofadrawortheweakerteamwinning |     | (6) |
| ------------------------------------------ | --- | --- |
Againassumingtheexpectedpayoffforall$1betsisµ,thefollowingconditionshold.
| P S2   | O S +P S1 = µ | (7) |
| ------ | ------------- | --- |
| P W    | O W +P S1 = µ | (8) |
| P W +P | S1 +P S2 = 1  | (9) |
Thisisasystemofthreelinearequationsinfourunknowns(thethreeprobabilitiesandtheexpected
payoff)sothereisnouniquesolution.
In another paper that uses Asian Handicap odds, but which does not focus on the average loss
ratesacrossbettypesthatisthefocusofthispaper,HegartyandWhelan(2023a)approachthisprob-
lembyusingtheFootball-DatadatasetdescribedhereandsettingP equaltothesampleaverageof
S1
thefractionofmatchesthanendinarefundforeachkindofhandicap. Theyshowthatforeachtype
ofAsianhandicapbetswitharefundelement,thefractionofbetsthatendinarefundisstableover
time and does not depend on observable factors such as the betting odds quoted on the match. See
theappendixfordetails. Giventhisresult,theyusetheaveragerealisedfractionofmatchesthatend
inarefundforeachhandicaptype(fullgoal,quartergoalandthree-quartergoal)involvingpotential
P
refunds as the probability of a refund, S1 . Conditional on this value, the other unknowns can be
solvedtogive
|     | (1−P )O |      |
| --- | ------- | ---- |
| P = | S1 W    |      |
| S2  |         | (10) |
O +O
S W
|     | (1−P S1 )O S |      |
| --- | ------------ | ---- |
| P = |              | (11) |
W
O S +O W
(1−P )O O
S1 S W
| µ = | P + | (12) |
| --- | --- | ---- |
S1 O +O
S W
Applying a similar method for the two hybrid bets, Hegarty and Whelan show the expected payoff

15
foreachis
(cid:18) (cid:19)
P P O O
µ =
S1
+ 1−
S1 S W
(13)
2 2 O +O
S W
Asnotedabove,thiscalculationismorecomplexthanthestandard“overround”calculations
5.2. Evidence
Tables9and10useourtwodatasetstocomparetherealizedaveragelossratesforeachtypeofAsian
Handicap with the estimated ex ante expected loss rates implied by our calculations just described.
The ex ante expected losses are extremely close to the realized averages, with the maximum differ-
ence being 0.07%.10 Indeed, Table 11 shows that, once the ex ante expected loss is controlled for,
there is no further statistical evidence of handicap type influencing the realized loss rates. The ex
anteexpectedlossfullyexplainsourfindingofdifferentlossratesacrossbets.
Figure 1 shows the estimated ex ante loss rates in the Football-Data dataset for each of the four
handicap types. The figure clearly illustrates that the distribution of expected losses for the integer
handicapistotheleftofthedistributionforhalfgoalhandicaps,withtheothertwohandicapshaving
distributionsthatareinbetween.
Figures2and3provideamorestarkillustrationofthepredictabilityofgreaterlossesforhalfgoal
handicapbetsrelativetointegerhandicaps. ForbothPinnaclesamples,thesechartsshowhistograms
of the expected loss rate for bets with a half goal handicap minus the corresponding expected loss
rate for bets on the same match that have integer handicaps. Almost all of the observations are
greater than zero, meaning the expected loss on Pinnacle’s half goal handicaps are systematically
higherthanforintegerhandicapbetsofferedonthesamematches. Wecanbeconfidentthateachof
thehandicapsandoddsquotedherebyPinnaclehadareasonablylargeamountofmoneyplacedon
them—iftheyweren’tattractingbettingvolume,Pinnaclewouldmovetheoddstomakethemmore
attractive. Thismeansbettorsaretakingonbetswithhalfgoalhandicapswhensuperioroptionsare
availabletothem.
10CalculatingtheprobabilityofarefundwasmorecomplexforthePinnacledataset. Wedidthisasfollows. Foreach
match,wechosethehandicapthatwasmostlikelytobeonechosenasthe“mainhandicap”byBuchdahlforhisdatasetas
theonewhichhadthesmallestabsolutevalueforthedifferencebetweentheodds. Wethenusedthefractionofmatches
intheFootballDatadatasetthatendedinarefundforthistypeofhandicap.

16
Table9: Meanexpectedexantelossandrealizedexpostlossratesforequalsizedbetsonall
options,organizedbyAsianHandicaptype(Football-Datadataset)
HandicapType
|                  | Integer | Ending.25 | Ending.5 | Ending.75 |
| ---------------- | ------- | --------- | -------- | --------- |
|                  | Mean    | Mean      | Mean     | Mean      |
| ExAnteLossRate   | 0.0317  | 0.0356    | 0.0421   | 0.0361    |
| RealizedLossRate | 0.0324  | 0.0361    | 0.0416   | 0.0357    |
| Odds             | 1.9240  | 1.9241    | 1.9226   | 1.9231    |
| Matches          | 23,730  | 29,250    | 20,762   | 10,488    |
Table10: Meanexpectedexantelossandrealizedexpostlossratesforequalsizedbetsonall
options,organizedbyAsianHandicaptype(Pinnaclesamples)
HandicapType
|                  | Integer | Ending.25 | Ending.5 | Ending.75 |
| ---------------- | ------- | --------- | -------- | --------- |
|                  | Mean    | Mean      | Mean     | Mean      |
| ExAnteLossRate   | 0.0293  | 0.0396    | 0.0473   | 0.0399    |
| RealizedLossRate | 0.0297  | 0.0384    | 0.0482   | 0.0400    |
| Matches          | 67,373  | 67,373    | 67,373   | 24,138    |

17
Table11: Regressionofrealisedlossesfromplacinganequalamountonallbetsonexantepredicted
losses(Football-Datadataset)
(1)
ExPostLoss
1.003∗∗∗
| ExAnteLoss |          | (0.0549) |
| ---------- | -------- | -------- |
| Ending.25  | -0.00019 | (0.0005) |
| Ending.5   | -0.0012  | (0.0008) |
| Ending.75  | -0.0011  | (0.0007) |
N
84,230
| R2  | 0.013 |     |
| --- | ----- | --- |
Standarderrorsinparentheses
Specificationalsoincludesseasonandleaguedummies.
∗p<0.05,∗∗p<0.01,∗∗∗p<0.001
Figure1: EstimatedexanteexpectedlossesbyAsianHandicapbettype(Football-Datadataset)

18
Figure2: Histogramofdifferencesinexanteexpectedlossesbetween0handicapand0.5handicap
whenbothareoffered(Pinnacledata)
Figure3: Histogramofdifferencesinexanteexpectedlossesbetweenminus1handicapandminus
1.5handicapwhenbothareoffered(Pinnacledata)

19
6. Explanations
What explains our findings? As noted above, we can point to two possible explanation. The first is
thattheresultsreflectthepreferencesofbettors. Theymaysimplypreferbetswithaclearwin/loss
outcometothoseinvolvingpotentialrefunds. SinceFriedmanandSavage(1948),oneoftheexplana-
tionsforwhypeoplegambleisthat,atleastforsufficientlylowstakes,gamblersenjoytheincreased
variance in expected utility associated with placing bets. Since refunds reduce this variance, book-
makersneedtooffergamblershigherexpectedreturnsforbetsthathavethepossibilityofarefund.
Forthisreason,eventhoughtheoddsaresetbybookmakers,onecanpossiblyinferthepreferences
ofgamblersfromtheseodds.
The second explanation is that the complexity of these bets mean that gamblers do not calculate
expectedreturnscorrectly. Thiscouldoccurifbettorsdonotfactorinthepossibilityofarefundwhen
calculatingtheexpectedvalueofabet. Asdiscussedabove,thereisawell-knownsimplecalculation
oftheexpectedreturnwhenthereisnorefundbutthiscalculationdoesnotgivethecorrectexpected
return when refunds are possible. The average decimal odds offered in this market are 1.92 and it
may be that bettors believe the average loss rates across all of these bets is 4% based on using the
standard overround or vig calculation. However, while this will be the average loss rate for bets
withhalf-goalhandicaps,averagelossratesforbetsthatallowforpossiblerefundswillbelower.
We favor this second explanation because the equality of average odds across all four kinds of
bets is precisely what we would expect if bettors are using the overround to assess the return on
bets. In contrast, the idea that bettors have a preference for definitive win or lose outcomes does
not predict that the size of the compensating differential for bets with refunds should exactly equal
theonepercentdifferenceinexpectedlossthatwedocumenthere. Itseemsanunlikelycoincidence
that bettors both have this preference against refunds and that the compensating differential that
makesthemindifferentacrossbettypesispreciselyequaltotheamountpredictedbythealternative
explanationofbettorsjudgingthebetsbasedontheoverroundcalculation.
Fromthepointofviewofthebookmakersthatoffertheseodds, itseemsalmostcertaintheyare
aware that they make more money on Asian Handicap bets that do not offer the possibility of a re-
fund. It is well known that the “sharp” bookmakers that dominate this market are willing to offer
very low margins and they are prepared to accept profit rates of about 3% on bets. For example, in
anotherdatasetthatwehaveanalyzedfeaturingmatchesfrom2019to2022,wefindthatPinnacleset
anaveragemarginof3%onhome/away/drawbetsonEuropeansoccer. Montone(2021)showsthat
optimal odds setting for bookmakers involves setting odds as a “markdown” on zero-profit odds
wherethesizeofthemarkdowndependsnegativelyontheelasticityofdemand. Ifthegamblersin
thismarketarenotsufficientlysensitivetothetrue“price”ofbetswithoutrefundsandarethuswill-
ingtotakebetsthatimplyprofitratesforbookmakersof4%,thebookmakerswillhavenoincentive
toimprovetheiroddstoequateexpectedreturnsacrossbettypes.

20
7. Other Inefficiencies?
Thetraditionalformulationofmarketefficiencyinbettingmarketsassumestheexpectedreturnonall
betsareequalandsoitisnotpossibletowinorlosesystematicallymoreorlesssimplybyadjusting
your betting strategy. The patterns we have documented suggest the Asian Handicap is not a fully
efficient market by this definition. This raise the question of whether Asian Handicap betting is
simply an inefficient market in which there are possibly multiple ways in which the odds do not
reflecttheunderlyingprobabilities. However,itturnsoutthat,onceonetakestheexpectedlossrates
onbetsasgiven,theAsianHandicapmarketisnotsubjecttosomeoftheotherwell-knownviolations
ofmarketefficiencythatoccurinfixedoddsbettingmarkets.
Forexample,HegartyandWhelan(2023a)showthatAsianHandicapbetsdonotexhibitfavorite-
longshotbias: SeeFigure4forillustration. Thisfigureshowstheaveragepayoutsfor$1betssorted
by the estimated probability of the bet winning a full payout, calculated using the methodology
described in the previous section. There is no clear pattern of bias across the estimated probability
ranges. Incontrast,forthesameFootball-Datadatasetusedhere,HegartyandWhelan(2023a)show
that bets on whether the home team or the away team will win, or whether there will be a draw
showahighlysignificantpatternoffavorite-longshotbias,apatternalreadyreportedforinasmaller
sample of matches from similar data sets by Buhagiar, Cortis and Newall (2018) and Angelini and
De Angelis (2019). Figure 5 shows the average payouts for $1 bets on home/away/draw outcomes
sortedbytheestimatedprobabilityofthebetwinning.
WehavealsoshownherehowrealizedlossratesforAsianHandicapbetsareveryclosetothose
predicted by the odds, once one factors in the probability of refunds occurring. However, Hegarty
andandWhelan(2023a,2023b)showthatthisisnotthecaseforhome/away/drawbettingandthis
discrepancy between ex ante and ex post loss rates is a function of the odds exhibiting a favorite-
longshot bias. So, despite the inefficiency we have documented here, along other dimensions, the
Asian Handicap’s odds appear to be quite efficient, as we might expect from a market featuring
substantialparticipationbyprofessionalgamblersandsyndicates.

21
Figure4: AveragepayoutsbyprobabilitydecilesforAsianHandicapbets,Football-Datadataset
Figure5: AveragepayoutsfortheprobabilitydecilesofHome/Away/Drawbets,Football-Data
dataset

22
8. Conclusions
We have shown that in a large online betting market, known to attract betting syndicates and pro-
fessional gamblers, there are systematic differences in loss rates across the types of bets based on
whetherthehandicapappliedtothestrongerteamisanintegerornot. Thelargestaveragelossrates
areforthosebetswherethehandicapendsin.5,meaningtherearenorefunds.
We have discussed two possible explanations for these results. The first explanation is that the
returndifferentialsreflectpreferencessuchthatbettorshaveapreferenceforbetswithoutthepossi-
bility of refunds: Bookmakers know that bettors dislike bets that feature potential refunds and thus
havetoofferslightlybetteroddsonthesebetstogetbettorstotakethemup. Thesecondexplanation
isthatbettorsevaluatetheattractivenessofbetsusingthetraditional“overround”or“vig”calcula-
tion method, even though this calculation is incorrect when bets feature potential refunds and thus
thepayoffstructureismorecomplex.
Wethinktheevidenceforthesecondexplanationisstrongerbecausethistheorypredictsthatthe
average odds offered for a full win on each of the bets should be the same and this is indeed what
is observed in the data. The preference-based explanation predicts the ranking of returns that we
observebutitseemsanunlikelycoincidencethatthecompensatingdifferentialsforoddsimpliedby
thistheorypreciselyequalthedifferentialpredictedbytheexplanationthatbettorsareassessingbets
withrefundsusingthetraditionaloverroundmethod.
In light of the large amounts of money placed in the Asian Handicap market and the gener-
ally well-informed nature of those who participate in it, we think it will be interesting to see if this
anomaly persists now that it has been publicly documented or whether it follows the pattern of
otherfinancialanomaliesintendingtodisappearonceithasbeenpublicised(seeZaremba,Umutlub
andMaydybura, 2020andShanaevandGhimire, 2021). Ifthepatternwehavedocumentedreflects
preferences, it seems likely to persist but if it represents mis-calculations, which is our preferred
explanation,thenitmayceasetoholdoncepublicised.

23
References
[1] Angelini,GiovanniandLucaDeAngelis(2019).“Efficiencyofonlinefootballbettingmarkets,”
InternationalJournalofForecasting,Volume35,pages712–721.
[2] Buhagiar, Ranier, Dominic Cortis, and Philip Newall (2015). “Why do some soccer bettors lose
more money than others?” Journal of Behavioural and Experimental Finance, Volume 18, pages
85-93.
[3] Carlin, Bruce(2019).“Strategicpricecomplexityinretailfinancialmarkets,”JournalofFinancial
Economics,Volume91,pages278-287.
[4] Cashmore, Vanessa, Neil Coster, David Forrest, Ian McHale and Babatunde Buraimo (2022).
“Female jockeys - what are the odds?” Journal of Economic Behavior and Organization, Volume
202,pages703-713.
[5] Davies, Rob (2022). Revealed: how bookies clamp down on successful gamblers and ex-
ploit the rest, The Guardian. www.theguardian.com/society/2022/feb/19/stake-factoring-
how-bookies-clamp-down-on-successful-gamblers
[6] Forrest, David and Ian McHale (2007) “Anyone for Tennis (Betting)?” The European Journal of
Finance,Volume13,pages751-768.
[7] Friedman, Milton and Leonard Savage (1948). “The utility snalysis of choices involving risk,”
JournalofPoliticalEconomy,Volume56,,pages279-304.
[8] Griffith,Richard(1949).“OddsadjustmentbyAmericanhorseracebettors,”AmericanJournalof
Psychology,Volume62,pages290–294.
[9] Hegarty,TadghandKarlWhelan(2023a).Forecastingsoccermatcheswithbettingodds: Atale
oftwomarkets.CEPRdiscussionpaperNo.17949.
[10] Hegarty, Tadgh and Karl Whelan (2023b). Calculating the bookmaker’s margin: Why bets lose
moreonaveragethanyouarewarned.Ataleoftwomarkets.CEPRdiscussionpaperNo.17948.
[11] Kalayci, Kenan (2015). “Price complexity and buyer confusion in markets,” Journal of Economic
BehaviorandOrganization,Volume111,pages154-168.
[12] Lunn, Peter and Marek Bohacek (2017). “Price transparency in residential electricity: Experi-
mentsforregulatorypolicy,”JournalofBehavioralEconomicsforPolicy,Volume1,pages31-37.
[13] McElvaney, Terence, Peter Lunn and Fe´idhlim McGowan (2018). “Do consumers understand
PCP car finance? An experimental investigation,” Journal of Consumer Policy, Volume 41, pages
229–255.

24
[14] Montone, Maurizio (2021). “Optimal pricing in the online betting market,” Journal of Economic
BehaviorandOrganization,Volume186,pages344-363.
O¨tting,
[15] Marius, Christian Deutscher, Carl Singleton and Luca De Angelis (2023). Gambling on
momentumincontests.UniversityofReading,DiscussionPaperNo.2023-08.
[16] Shanaev,SavvaandBinamGhimire(2021).“Efficientscholars: Academicattentionandthedis-
appearanceofanomalies,”TheEuropeanJournalofFinance,Volume27,pages278-304
[17] Snowberg,ErikandJustinWolfers(2008).“Examiningexplanationsofamarketanomaly: Pref-
erencesorperceptions?” inHandbookofSportsandLotteryMarkets,Elsevier.
[18] Zaremba,Adam,MehmetUmutlubandAlinaMaydybura(2020).“Wherehavetheprofitsgone?
Marketefficiencyandthedisappearingequityanomaliesincountryandindustryreturns,”Jour-
nalofBankingandFinance,Volume121.Article105966.
| A Evidence | on  | Predictability | of  | Refunds |     |     |     |
| ---------- | --- | -------------- | --- | ------- | --- | --- | --- |
Here we provide evidence to support our approach of setting the probability of refunds equal to a
fixed number for each type of handicap. If the probability of a refund varied systematically across
matches, then our approach could be flawed and a correct calculation of expected losses would re-
quireamatch-by-matchadjustmentfortherefundprobability.
To test whether refunds were predictable, we estimated the following specification for all three
typesofbetswhererefundsarepossible
|     |      | 22       | 11       | 3        |           |      |      |
| --- | ---- | -------- | -------- | -------- | --------- | ---- | ---- |
|     |      | (cid:88) | (cid:88) | (cid:88) |           |      |      |
|     | R    | = α L    | + β S    | + δ H +η | O +η O    | +u   |      |
|     | ijkq | j        | j k      | k q q    | 1 iH 2 iA | ijkq | (14) |
q=1
|     |     | j=1 | k=1 |     |     |     |     |
| --- | --- | --- | --- | --- | --- | --- | --- |
whereR equals1ifarefundwasissuedformatchiinleaguej andseasonk withhandicaptype
ijkq
| q andequalszerootherwiseandO |     |     | andO  |                                            |     |     |     |
| ---------------------------- | --- | --- | ----- | ------------------------------------------ | --- | --- | --- |
|                              |     |     | iH iA | aretheAsianHandicapoddsforthebetsonthehome |     |     |     |
andawayteams. TheH aredummiesforthethreehandicaptypesfeaturingrefunds.
q
Table 12 reports the results from estimation of this regression via weighted least squares for the
63,468matchesthathadthepossibilityofarefundoccurring,wheretheestimatedhandicap-specific
averagerateofrefundisusedtoconstructmatch-specificvariancesforweightingpurposes.11 None
of the year dummies are significant, implying the probability of refunds occurring has been stable
across seasons. We also do not find any significant effect of either the home or away odds. We do
find evidence that refunds are most likely for bets with handicaps ending in .25 and least likely for
11SimilarresultsareobtainedfromProbitestimation.

25
betswithhandicapsendingin.75. Forthisreason,togenerateourprobabilityestimates,weestimate
the probabilities of a refund separately for each of the three relevant handicap types as the sample
average fractions of bets that end in refunds for each type. One concern with this procedure is that
it uses data from the full sample, so information about future matches is being used to “forecast”
matches occurring at a time when this information is not available. However, we obtain the same
results if we only use estimates of the probability of a refund from seasons prior to when matches
occurred.
We can summarize the evidence on refunds as follows: The fraction of refunds that occur for
eachtypeofhandicapisstableandpredictableovertimebutthereisnoinformationavailableinthe
bettingoddsthathelppredictwhichspecificmatcheswillgeneraterefunds.
Table12: Weightedleastsquaresregressionpredictingrefunds
|                       | Coefficients | StandardErrors |
| --------------------- | ------------ | -------------- |
| HomeOdds              | 0.0316       | (0.0539)       |
| AwayOdds              | 0.0235       | (0.0546)       |
| 2012Season            | -0.00235     | (0.00831)      |
| 2013Season            | -0.00360     | (0.00866)      |
| 2014Season            | 0.00493      | (0.00855)      |
| 2015Season            | -0.00215     | (0.00851)      |
| 2016Season            | 0.00493      | (0.00855)      |
| 2017Season            | -0.00449     | (0.00836)      |
| 2018Season            | -0.00210     | (0.00826)      |
| 2019Season            | 0.00353      | (0.00856)      |
| 2020Season            | 0.000989     | (0.00836)      |
| 2021Season            | 0.00952      | (0.00838)      |
| HandicapTypeending.25 | 0.00884∗     | (0.00400)      |
| HandicapTypeending.75 | -0.0260∗∗∗   | (0.00521)      |
| N                     | 63,468       |                |
| R2                    | 0.003        |                |
Thebaselinebethererelatestoamatchin2011withanintegerhandicap.
Specificationalsoincludesdummyvariablesforeachleague.
∗p<0.05,∗∗p<0.01,∗∗∗p<0.001
