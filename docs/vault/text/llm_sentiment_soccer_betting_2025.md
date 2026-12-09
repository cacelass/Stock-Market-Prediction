Multi-Agent GraphRAG: A Text-to-Cypher Framework for Labeled Property
Graphs
AntonGusarov1,2,AnastasiaVolkova2,ValentinKhrulkov1,AndreyKuznetsov1,2,3,
EvgeniiMaslov1,2,IvanOseledets1,2
1AIRI,2Skoltech,3InnopolisUniversity
Correspondingauthor:gusarov@airi.net
Preprint
Abstract knowledge graphs, Labeled Property Graphs (LPGs) pro-
5202 voN 11  ]IA.sc[  1v47280.1152:viXra
videamoreexpressivealternativesupportingrichattributes
| While | Retrieval-Augmented |     |     | Generation | (RAG) | methods |     |     |     |     |     |     |     |     |
| ----- | ------------------- | --- | --- | ---------- | ----- | ------- | --- | --- | --- | --- | --- | --- | --- | --- |
onbothnodesandedges,flexibleschemas,andnativecom-
| commonly     | draw | information |     | from unstructured |      | documents,  |     |            |                  |       |       |           |     |         |
| ------------ | ---- | ----------- | --- | ----------------- | ---- | ----------- | --- | ---------- | ---------------- | ----- | ----- | --------- | --- | ------- |
|              |      |             |     |                   |      |             |     | patibility | with declarative | graph | query | languages |     | such as |
| the emerging |      | paradigm    | of  | GraphRAG          | aims | to leverage |     |            |                  |       |       |           |     |         |
Cypher.
| structured | data | such | as knowledge | graphs. | Most | existing |     |     |     |     |     |     |     |     |
| ---------- | ---- | ---- | ------------ | ------- | ---- | -------- | --- | --- | --- | --- | --- | --- | --- | --- |
GraphRAG efforts focus on Resource Description Frame- However, applying RAG methods to LPGs introduces
work(RDF)knowledgegraphs,relyingontriplerepresenta- distinct challenges. Compared to RDF graphs with fixed
tionsandSPARQLqueries.However,thepotentialofCypher ontologiesandtriple-based(subject-predicate-object)struc-
and Labeled Property Graph (LPG) databases to serve as tures, LPGs exhibit greater schema variability and require
scalable and effective reasoning engines within GraphRAG support for multi-hop traversal, typed relationships, and
| pipelines | remains | underexplored |     | in current | research |     | litera- |                 |            |       |        |               |     |      |
| --------- | ------- | ------------- | --- | ---------- | -------- | --- | ------- | --------------- | ---------- | ----- | ------ | ------------- | --- | ---- |
|           |         |               |     |            |          |     |         | attribute-level | reasoning. | These | issues | are amplified |     | when |
ture.Tofillthisgap,weproposeMulti-AgentGraphRAG,a
adaptingRAGpipelinesforstructuredqueryingtasks,where
modularLLMagenticsystemfortext-to-Cypherquerygen-
|     |     |     |     |     |     |     |     | the system | must retrieve | information |     | by constructing |     | cor- |
| --- | --- | --- | --- | --- | --- | --- | --- | ---------- | ------------- | ----------- | --- | --------------- | --- | ---- |
erationservingasanaturallanguageinterfacetoLPG-based
rectandexecutablegraphqueries.Recenteffortshaveshown
| graph | data. Our | proof-of-concept |     | system | features | an  | LLM- |     |     |     |     |     |     |     |
| ----- | --------- | ---------------- | --- | ------ | -------- | --- | ---- | --- | --- | --- | --- | --- | --- | --- |
promiseinstructuredgeneration,butprimarilyfocusontab-
basedworkflowforautomatedCypherqueriesgenerationand
execution, using Memgraph as the graph database backend. ularorRDFformats.Incontrast,LLM-basedqueryingover
Iterative content-aware correction and normalization, rein- full-schemaLPGsremainsunderexplored.
forcedbyanaggregatedfeedbackloop,ensuresbothseman- We address the gap in enabling natural language in-
ticandsyntacticrefinementofgeneratedqueries.Weevaluate terfaces for Cypher-based question answering over prop-
oursystemontheCypherBenchgraphdatasetcoveringsev- erty graphs, with a particular focus on high-impact do-
eralgeneraldomainswithdiversetypesofqueries.Inaddi- mains such as digital construction. Our approach centers
tion,wedemonstrateperformanceoftheproposedworkflow
|     |     |     |     |     |     |     |     | on a multi-agent | GraphRAG |     | workflow | that | interprets | user |
| --- | --- | --- | --- | --- | --- | --- | --- | ---------------- | -------- | --- | -------- | ---- | ---------- | ---- |
onapropertygraphderivedfromtheIFC(IndustryFounda-
queries,interactswithagraphdatabase,anditerativelygen-
| tionClasses) |     | data,representing |     | adigital | twinof | abuilding. |     |     |     |     |     |     |     |     |
| ------------ | --- | ----------------- | --- | -------- | ------ | ---------- | --- | --- | --- | --- | --- | --- | --- | --- |
eratesschema-compliantCypherqueries.Asnotedby(Han
| This highlights |     | how | such an | approach | can bridge | AI  | with |               |          |           |     |             |     |          |
| --------------- | --- | --- | ------- | -------- | ---------- | --- | ---- | ------------- | -------- | --------- | --- | ----------- | --- | -------- |
|                 |     |     |         |          |            |     |      | et al. 2025), | GraphRAG | pipelines |     | must manage |     | diverse, |
real-worldapplicationsatscale,enablingindustrialdigitalau-
|     |     |     |     |     |     |     |     | interdependent, | and domain-specific |     |     | information | with | non- |
| --- | --- | --- | --- | --- | --- | --- | --- | --------------- | ------------------- | --- | --- | ----------- | ---- | ---- |
tomationusecases.
transferablesemantics.Buildingonthisinsight,weempha-
sizeexplicitqueryentityverification,LLM-drivenobserva-
Introduction tion, and database-grounded feedback to support robust it-
|                 |     |           |     |         |          |     |        | erative query   | refinement. | In  | this paper  | we introduce |     | Multi-   |
| --------------- | --- | --------- | --- | ------- | -------- | --- | ------ | --------------- | ----------- | --- | ----------- | ------------ | --- | -------- |
| Graph databases |     | are NoSQL |     | systems | designed | to  | manage |                 |             |     |             |              |     |          |
|                 |     |           |     |         |          |     |        | Agent GraphRAG, | a system    |     | for natural | language     |     | querying |
graph-structureddata,typicallybasedonthepropertygraph
model(Angles2018).Theyareincreasinglyadoptedacross over property graphs. Our architecture includes query gen-
eration,schemaandqueryentityidentifiersverification,exe-
| diverse | domains | from | bioscience | (Walsh, | Mohamed, |     | and |     |     |     |     |     |     |     |
| ------- | ------- | ---- | ---------- | ------- | -------- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
cution,andfeedback-drivenrefinement.Wedemonstrateits
Nova´cˇek2020)toinfrastructure(Donkers,Yang,andBaken
|     |     |     |     |     |     |     |     | effectiveness | on both | benchmark | (CypherBench |     | (Feng, | Pa- |
| --- | --- | --- | --- | --- | --- | --- | --- | ------------- | ------- | --------- | ------------ | --- | ------ | --- |
2020)asapowerfulabstractionforrepresentinginterlinked
|               |      |            |     |                   |     |        |     | picchio, | and Rahman | 2025)) | and domain-specific |     |     | datasets, |
| ------------- | ---- | ---------- | --- | ----------------- | --- | ------ | --- | -------- | ---------- | ------ | ------------------- | --- | --- | --------- |
| entities with | rich | semantics, |     | both in knowledge |     | graphs | and |          |            |        |                     |     |     |           |
in specialized domain-specific databases. In this work, we providinginsightsintoitsperformanceandlimitations.
explorehowlargelanguagemodels(LLMs)canserveasnat-
LabeledPropertyGraphs
urallanguageinterfacetocomplextechnicaldataencodedin
propertygraphs. A property graph is a labeled directed multi-graph defined
Retrieval-Augmented Generation (RAG) has emerged as asatuple(Anglesetal.2024):
| a prominent | strategy |     | for grounding | LLM | outputs |     | in struc- |     |     |     |     |     |     |     |
| ----------- | -------- | --- | ------------- | --- | ------- | --- | --------- | --- | --- | --- | --- | --- | --- | --- |
G =(N,E,ρ,λ,σ)
| tured or | semi-structured |                 | sources. | While     | most | RAG          | ap- |        |     |     |     |     |     |     |
| -------- | --------------- | --------------- | -------- | --------- | ---- | ------------ | --- | ------ | --- | --- | --- | --- | --- | --- |
| proaches | rely            | on unstructured |          | documents |      | or RDF-based |     | where: |     |     |     |     |     |     |

– N isafinitesetofnodes(vertices), bases.KBQAapproachestypicallyfallintotwomaincate-
gories(Luoetal.2024):(i)semanticparsingmethods,which
– Eisafinitesetofedges(relationships),disjointfromN,
|       |     |                                      |     |     |     |     |     | convert | natural | language | queries |     | into executable |     | logical |
| ----- | --- | ------------------------------------ | --- | --- | --- | --- | --- | ------- | ------- | -------- | ------- | --- | --------------- | --- | ------- |
| – ρ:E | →(N | ×N)isatotalfunctionthatassignstoeach |     |     |     |     |     |         |         |          |         |     |                 |     |         |
formsovertheknowledgebase,and(ii)informationretrieval
edgeitssourceandtargetnodes,
|     |     |     |     |     |     |     |     | methods, | which | retrieve | relevant | subgraphs |     | or facts | to in- |
| --- | --- | --- | --- | --- | --- | --- | --- | -------- | ----- | -------- | -------- | --------- | --- | -------- | ------ |
– λ : (N ∪ E) → P + (L) is a partial function assigning formtheanswergenerationprocess(Jiangetal.2024,2023;
each node or edge a finite non-empty set of labels from Pengetal.2024).ThecloselyrelatedconceptofGraphRAG
aninfinitelabelsetL,
extendsIR-basedKBQAbyleveraginggraph-structuredre-
– σ :(N∪E)×P →P + (V)isapartialfunctionassigning trievalmechanisms,effectivelytreatingIR-basedKBQAas
each property key from the infinite set P a finite non- aspecialcasewithinabroaderframeworkforstructuredin-
| emptysetofvaluesfromV. |     |                                          |     |     |     |     |     | formationaccess(Hanetal.2025). |     |          |          |     |         |          |        |
| ---------------------- | --- | ---------------------------------------- | --- | --- | --- | --- | --- | ------------------------------ | --- | -------- | -------- | --- | ------- | -------- | ------ |
| Here,P                 |     | (X)denotesthesetofallfinitenon-emptysub- |     |     |     |     |     |                                |     |          |          |     |         |          |        |
|                        | +   |                                          |     |     |     |     |     | Text-to-SQL                    |     | Semantic | Parsing. |     | Natural | language | inter- |
setsofasetX.
|     |        |     |     |     |     |             |     | faces (NLI) | to  | relational | databases |     | continue | to attract | vast |
| --- | ------ | --- | --- | --- | --- | ----------- | --- | ----------- | --- | ---------- | --------- | --- | -------- | ---------- | ---- |
|     | path π |     |     |     | G = | (N,E,ρ,λ,σ) |     |             |     |            |           |     |          |            |      |
A in a property graph is a attentioninappliedAIresearch.Thesketch-basedapproach
finitealternatingsequenceofnodesandedges: isoneoftheearliestmethodsofstructuredsynthesisingen-
eralandofcodeinparticular(Solar-Lezama2009;Lietal.
|     |     | π =(n | ,e ,n | ,e ,...,e | ,n  | )   |     |        |           |      |         |        |     |                  |     |
| --- | --- | ----- | ----- | --------- | --- | --- | --- | ------ | --------- | ---- | ------- | ------ | --- | ---------------- | --- |
|     |     |       | 1 1   | 2 2       | k   | k+1 |     |        |           |      |         |        |     |                  |     |
|     |     |       |       |           |     |     |     | 2023b) | that maps | user | queries | to SQL | by  | first predicting | a   |
such that k ≥ 0, n ∈ N, e ∈ E, and for all 1 ≤ i ≤ k, high-level SQL pattern and then performing slot filling to
|     |     |     | i   | i   |     |     |     |     |     |     |     |     |     |     |     |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
ρ(e )=(n ,n ). generate the complete query(Xu, Liu, and Song 2017; Yu
| i   | i      | i+1  |       |            |     |                   |     |              |     |     |     |     |     |     |     |
| --- | ------ | ---- | ----- | ---------- | --- | ----------------- | --- | ------------ | --- | --- | --- | --- | --- | --- | --- |
| The | length | of π | is k, | the number | of  | edge identifiers. | A   | etal.2018a). |     |     |     |     |     |     |     |
Seq2SQL(Zhong,Xiong,andSocher2017)introducesa
| path | of length | zero | is simply | a single | node. | The | path label |     |     |     |     |     |     |     |     |
| ---- | --------- | ---- | --------- | -------- | ----- | --- | ---------- | --- | --- | --- | --- | --- | --- | --- | --- |
λ(π)istheconcatenationoftheedgelabels:λ(e 1 )...λ(e k ). sequence-to-sequencemodelwithreinforcementlearningto
generateSQLqueriesfromnaturallanguage,andbelongsto
RelatedWork the seq2seq (sequence-to-sequence) family of text-to-SQL
methods(Lietal.2023a).
WhiletheCypherlanguage(Francisetal.2018)hasbecome
|     |     |     |     |     |     |     |     | Tree- | or structure-based |     | methods |     | include | bottom-up | se- |
| --- | --- | --- | --- | --- | --- | --- | --- | ----- | ------------------ | --- | ------- | --- | ------- | --------- | --- |
thede-factostandardforqueryingpropertygraphsingraph
manticparsersthatconstructSQLqueriesfromsemantically
databasesystemslikeNeo4jandhassignificantlyinfluenced
meaningfulsubtrees.AnotableexampleisRAT-SQL(Wang
| the ISO/IEC     |     | 39075:2024 |            | GQL   | standard  | (ISO/IEC | 2024),     |              |       |            |     |                  |      |             |        |
| --------------- | --- | ---------- | ---------- | ----- | --------- | -------- | ---------- | ------------ | ----- | ---------- | --- | ---------------- | ---- | ----------- | ------ |
|                 |     |            |            |       |           |          |            | et al. 2021) | which | introduces |     | a relation-aware |      | transformer |        |
| its application |     | to         | LLM-backed | graph | reasoning |          | and struc- |              |       |            |     |                  |      |             |        |
|                 |     |            |            |       |           |          |            | that models  | the   | question   | and | schema           | as a | relational  | graph, |
turedknowledgeextractionremainslimited.Incontrast,the
|          |             |     |           |     |       |         |        | enabling | effective | schema | linking | and | structured |     | represen- |
| -------- | ----------- | --- | --------- | --- | ----- | ------- | ------ | -------- | --------- | ------ | ------- | --- | ---------- | --- | --------- |
| Resource | Description |     | Framework |     | (RDF) | and the | SPARQL |          |           |        |         |     |            |     |           |
tationlearningfortext-to-SQLparsing.SmBoP(Rubinand
| query | language | have | seen | extensive | adoption | in  | semantic |              |     |         |               |     |           |         |     |
| ----- | -------- | ---- | ---- | --------- | -------- | --- | -------- | ------------ | --- | ------- | ------------- | --- | --------- | ------- | --- |
|       |          |      |      |           |          |     |          | Berant 2021) |     | employs | a chart-based |     | bottom-up | decoder | to  |
reasoningtasksandintegrationwithlargelanguagemodels.
|     |          |            |     |             |        |       |        | generate    | SQL | queries | as compositional |        | trees, | coupled | with      |
| --- | -------- | ---------- | --- | ----------- | ------ | ----- | ------ | ----------- | --- | ------- | ---------------- | ------ | ------ | ------- | --------- |
| The | existing | literature |     | on property | graphs | tends | to em- |             |     |         |                  |        |        |         |           |
|     |          |            |     |             |        |       |        | the RAT-SQL |     | encoder | to jointly       | encode | the    | user    | utterance |
phasizealgorithmicandmodel-levelapproachesoverquery-
anddatabaseschema.
levelexecutionandsemantics.
|     |     |     |     |     |     |     |     | SyntaxSQLNet |     | (Yu | et al. | 2018b) | introduces |     | a syntax |
| --- | --- | --- | --- | --- | --- | --- | --- | ------------ | --- | --- | ------ | ------ | ---------- | --- | -------- |
GraphRAG. Retrieval augmented generation on graphs tree-based decoder that leverages SQL grammar to gener-
(GraphRAG)isanovelparadigmthatextendsconventional atecomplexSQLqueries,enablinggeneralizationtounseen
retrieval-augmentedgeneration(RAG)byincorporatingex- schemasandcompositionalstructures.Itbelongstothefam-
istingorgeneratingon-the-gograph-structureddataasare- ilyofgrammar-basedorsyntax-constraineddecodingmeth-
ods,whichguidequerygenerationusingformalproduction
| trieval | source | for | more | accurate, | interpretable, |     | and multi- |     |     |     |     |     |     |     |     |
| ------- | ------ | --- | ---- | --------- | -------------- | --- | ---------- | --- | --- | --- | --- | --- | --- | --- | --- |
hop reasoning. Although research on GraphRAG has ex- rulestoensuresyntacticcorrectness.
| panded, | it  | remains | fragmented |     | with a | focus on | knowl- |                            |     |     |     |     |                      |     |     |
| ------- | --- | ------- | ---------- | --- | ------ | -------- | ------ | -------------------------- | --- | --- | --- | --- | -------------------- | --- | --- |
|         |     |         |            |     |        |          |        | LLMMulti-AgentText-to-SQL. |     |     |     |     | Recentstudiesadoptan |     |     |
edgeanddocumentgraphslimitingapplicationinotherdo-
agent-basedapproachtoText-to-SQLgenerationleveraging
| mains | (Han | et al. | 2025). | According | to  | (Peng et | al. 2024) |     |     |     |     |     |     |     |     |
| ----- | ---- | ------ | ------ | --------- | --- | -------- | --------- | --- | --- | --- | --- | --- | --- | --- | --- |
GraphRAGcanbesplitintothreestages:graph-basedindex- modulardesigntosplitthetaskacrossmultiplespecialized
agents.Unlikemonolithicmodels,thissetuppromotestask-
ing,graph-guidedretrieval,andgraph-enhancedgeneration.
|     |     |     |     |     |     |     |     | specific | delegation | and | inter-agent |     | collaboration |     | for scala- |
| --- | --- | --- | --- | --- | --- | --- | --- | -------- | ---------- | --- | ----------- | --- | ------------- | --- | ---------- |
Together,theyenablestructuredretrievalandresponsesyn-
bilityandcoordination.OneexampleisCHASE-SQL(Pour-
thesisbytransforminggraphdataintoformatsoptimizedfor
rezaetal.2024)whichharnessesmultipleLLMstogenerate
LLM-basedgeneration.GraphRAGproposedin(Edgeetal.
|     |     |     |     |     |     |     |     | diverse | SQL candidates |     | by decomposing |     | complex |     | queries, |
| --- | --- | --- | --- | --- | --- | --- | --- | ------- | -------------- | --- | -------------- | --- | ------- | --- | -------- |
2025)combinesRAGandquery-focusedsummarizationby
|     |     |     |     |     |     |     |     | simulating | execution |     | plans via | chain-of-thought |     |     | reasoning, |
| --- | --- | --- | --- | --- | --- | --- | --- | ---------- | --------- | --- | --------- | ---------------- | --- | --- | ---------- |
usinganLLMtobuildanentity-basedgraphindexandgen-
|     |     |     |     |     |     |     |     | and providing |     | instance-specific |     | few-shot |     | examples, | with |
| --- | --- | --- | --- | --- | --- | --- | --- | ------------- | --- | ----------------- | --- | -------- | --- | --------- | ---- |
eratecommunitysummaries,enablingscalablequestionan-
|     |     |     |     |     |     |     |     | a dedicated | selection |     | agent | ranking | outputs | through | pair- |
| --- | --- | --- | --- | --- | --- | --- | --- | ----------- | --------- | --- | ----- | ------- | ------- | ------- | ----- |
sweringoverlarge,privatetextcorpora.
wisecomparisonusingafine-tunedLLM.Mac-SQL(Wang
KnowledgeBaseQuestionAnswering(KBQA). KBQA etal.2025)frameworkfeaturesacentraldecomposeragent
represents a task of generating precise answers to natural forfew-shotchain-of-thoughtText-to-SQLgeneration,sup-
language queries by reasoning over structured knowledge ported by expandable auxiliary agents that dynamically as-

Figure 1: State diagram outlining the proposed Multi-Agent GraphRAG workflow for Cypher-based information retrieval on
propertygraphs.
sistwithsub-databaseretrievalandSQLrefinement.Alpha- to graph databases. However, this is based on the Chinese
SQL(Lietal.2025)tacklesthechallengesofzero-shotText- language OwnThink knowledge graph and not available
to-SQL by combining Monte Carlo Tree Search (MCTS) for direct download. (Feng, Papicchio, and Rahman 2025)
with an LLM-based action model and self-supervised re- present CypherBench, a benchmark for evaluating LLM-
ward. basedquestionansweringoverfull-schemapropertygraphs
using Cypher, built on Wikidata-derived datasets with di-
Agent-BasedGraphReasoning. Severalrecentpaperson
versequerytypesalignedtorealisticgraphschemas.(Tiwari
iterativeagent-basedmethodsaimedatgraphdata.
etal.2025)introduceAuto-Cypher,afullyautomatedLLM-
The Graph Chain-of-Thought solution (Jin et al. 2024)
supervised pipeline for generating and verifying synthetic
tackles the LLM graph reasoning problem with three-step
Text2Cyphertrainingdata(SynthCypher)andintroducesan
iterations:reasoning,interaction,andexecution.
adapted SPIDER-Cypher benchmark to address the lack of
BasedonGraph-CoTideas,(Gaoetal.2025)proposesa
evaluationstandardsinthisdomain.
multi-agentGraphRAGapproachaddressingQAtaskswith
Incomparisontopriorworkthatprimarilyfocusonstatic
cooperativeagenticKGexplorationandextractionstrategies
prompt-basedCyphergenerationordatasetconstructionfor
searchsupportedbyamulti-perspectiveself-reflectionmod-
benchmarking, our approach introduces a modular multi-
ulethatrefinesreasoningstrategy.
agentGraphRAGworkflowthatemphasizesiterativerefine-
Text-to-Cypher. (Hornsteineretal.2024)developamod- ment, named entity verification, and aggregated semantic-
ularnaturallanguageinterfaceforNeo4jusingGPT-4Turbo syntacticfeedback.Crucially,oursystemintegratesruntime
to perform Cypher query generation, database selection, interaction with the graph database to detect and correct
anderrorcorrection,employingthedesignscienceresearch bothhallucinationsandlogicalerrors.Incontrastto(Horn-
methodology and reporting high accuracy in few-shot sce- steineretal.2024),whichtargetsNeo4j,weimplementour
narios for practical Text-to-Cypher tasks on CLEVR graph workflowonMemgraph,demonstratingbroaderapplicabil-
dataset(MackandJefferson2018),representingatransport ity to LPG-compatible backends where runtime efficiency
transitnetwork. is critical. Additionally, we test the system on industry-
(ChatterjeeandDethlefs2022)presentanautomatedQA gradeusecases,specificallyIFC-baseddigitalbuildingrep-
system for wind turbine maintenance that uses a semantic resentations,extendingbeyondgeneral-purposeorsynthetic
parser to convert natural language queries into Cypher for datasetsintotheAEC(Architecture,Engineering,andCon-
interactive decision-making support, and release a domain- struction)domain.
specificdatasetofquestion-Cypherpairsforthispurpose.
Implementation
Quite a few question-to-Cypher datasets are publicly
available. SpCQL (Guo et al. 2022) introduces the first WeproposeanLLMworkflowthatadoptsamodularagentic
large-scale Text-to-Cypher (Text-to-CQL) semantic pars- architecturewithafeedback-drivenrefinementlooptoover-
ing dataset containing 10,000 natural language and Cypher comethelimitationsofstandaloneLLMsintext-to-Cypher
query pairs over a Neo4j graph, highlighting the unique generation by leveraging their reasoning capabilities for it-
challenges of Cypher compared to SQL and exposing the erativeimprovement(Quetal.2024).Figure1providesan
limitations of existing Text-to-SQL models when applied overviewofthesystemcomponentsanddataflow.

Theimplementationcodealongwiththeexperimentalre- queriestothedatabase.Foranyentitynotfound,indicat-
sultsispubliclyavailableat:https://github.com/your-repo. ing likely hallucination, the module initiates a two-step
|                                |     |     |     |                   |     |     |     | recovery | process. |     | First, it | retrieves | candidate |     | replace- |
| ------------------------------ | --- | --- | --- | ----------------- | --- | --- | --- | -------- | -------- | --- | --------- | --------- | --------- | --- | -------- |
| AgentRolesandResponsibilities. |     |     |     | Theworkflowiscom- |     |     |     |          |          |     |           |           |           |     |          |
mentsbasedonthenormalizedLevenshteinsimilarityra-
| posed of seven | cooperating |      | agents       | and | one graph | database |      |               |     |        |         |     |           |        |     |
| -------------- | ----------- | ---- | ------------ | --- | --------- | -------- | ---- | ------------- | --- | ------ | ------- | --- | --------- | ------ | --- |
|                |             |      |              |     |           |          |      | tio (Bachmann |     | 2024). | Second, | it  | leverages | an LLM | to  |
| query executor | module,     | each | specializing |     | in a      | distinct | sub- |               |     |        |         |     |           |        |     |
semanticallyrankallexistingentitiesofthesametypein
task.
thedatabase,selectingthemostcontextuallyappropriate
| 1. Query | Generator | formulates |     | a Cypher | query | based | on  | alternative. |     |     |     |     |     |     |     |
| -------- | --------- | ---------- | --- | -------- | ----- | ----- | --- | ------------ | --- | --- | --- | --- | --- | --- | --- |
the user question in natural language. The query should 6. Instructions Generator synthesizes revision instruc-
be both syntactically correct and semantically aligned tions based on the verification results targeting halluci-
| with the | user intent. | The   | generation |        | is grounded |           | on the |       |             |      |                  |          |          |           |        |
| -------- | ------------ | ----- | ---------- | ------ | ----------- | --------- | ------ | ----- | ----------- | ---- | ---------------- | -------- | -------- | --------- | ------ |
|          |              |       |            |        |             |           |        | nated | or misnamed |      | entities.        | It takes | as input | the       | struc- |
| provided | context      | graph | schema     | to the | model,      | including |        |       |             |      |                  |          |          |           |        |
|          |              |       |            |        |             |           |        | tured | feedback    | from | the Verification |          | Module,  | including |        |
node and pairwise relationship descriptions. In subse- whichentitiesfailedtomatchthedatacontent.Foreach
quent iterations, if the first-shot generation was not ac- invalidcomponent,itgeneratesacorrectionproposalby
cepted, the agent takes aggregated feedback from the combining:(i)edit-basedsuggestionsderivedfromhigh-
| Evaluator | and | Verification | agents | to  | refine | the previous |     |            |     |               |     |                   |     |          |     |
| --------- | --- | ------------ | ------ | --- | ------ | ------------ | --- | ---------- | --- | ------------- | --- | ----------------- | --- | -------- | --- |
|           |     |              |        |     |        |              |     | similarity |     | alternatives, | and | (ii) semantically |     | grounded |     |
revisionoftheCypherquery.
|     |     |     |     |     |     |     |     | recommendations |     | ranked | by  | the LLM. | The | output | is a |
| --- | --- | --- | --- | --- | --- | --- | --- | --------------- | --- | ------ | --- | -------- | --- | ------ | ---- |
2. GraphDatabaseExecutorinterfaceswiththeunderly- conciseinstructiontoguidetheQueryGeneratoronhow
inggraphdatabaseengine(Memgraphinourcase)toex- torevisethequery.
ecute the generated Cypher query and retrieve the out- 7. FeedbackAggregatorintegratestheoutputsofboththe
come,whichmayconsistofstructuredresultdata,aner- QueryEvaluatorandtheVerificationModuleintoauni-
ror message, or an empty result set. The latter is com- fied correction strategy. It consolidates signals such as
monwhentheQueryGenerator’sLLMincorrectlyrefer- semantic inconsistencies, execution errors, and naming
| ences attribute |     | names, | often due | to hallucinations |     |     | or in- |            |     |            |            |     |                 |     |       |
| --------------- | --- | ------ | --------- | ----------------- | --- | --- | ------ | ---------- | --- | ---------- | ---------- | --- | --------------- | --- | ----- |
|                 |     |        |           |                   |     |     |        | mismatches |     | to produce | structured |     | and prioritized |     | feed- |
sufficientdatainthegraphschema. back. This aggregated feedback is the basis for guiding
3. QueryEvaluatorisresponsibleforassessingtheseman- thesubsequentcorrectionofthequery,ensuringthatboth
tic and logical adequacy of the generated Cypher query logicalsoundnessandschemacomplianceareaddressed.
relative to the user’s intent and the correctness of the 8. Accepted queries are passed to the Interpreter, which
query results. Functionally, it serves as an LLM-based finallygeneratesaconcise,domain-relevantnaturallan-
| critic (McAleese |     | et al. | 2024; | Yang | et al. | 2025) | within | guageanswer. |     |     |     |     |     |     |     |
| ---------------- | --- | ------ | ----- | ---- | ------ | ----- | ------ | ------------ | --- | --- | --- | --- | --- | --- | --- |
ourpipeline.Theevaluatorispromptedtoanalyzethree
Eachagentinourpipelineisguidedbyasystemprompt
keyaspects:(1)consistencybetweentheuser’sintended
|     |     |     |     |     |     |     |     | tailored | to its | role. The | complete |     | prompt | templates | are |
| --- | --- | --- | --- | --- | --- | --- | --- | -------- | ------ | --------- | -------- | --- | ------ | --------- | --- |
semanticsanditsnaturallanguageexplanation,(2)align-
|     |     |     |     |     |     |     |     | provided | in the | public | implementation: |     | https://github.com/ |     |     |
| --- | --- | --- | --- | --- | --- | --- | --- | -------- | ------ | ------ | --------------- | --- | ------------------- | --- | --- |
mentofthequerylogicwiththeuserquestion,and(3)va-
your-repo.
lidityandinformativenessofthereturnedresults.Based
on this assessment, it outputs both structured feedback Self-Correction Loop. The iterative schema-aware cor-
andadiscretequerygradefromtheset:
rectionandnormalizationisacriticalmechanismforboost-
• Accept:thequeryiserror-freeandthereturnedresults ingqueryaccuracyandsemanticalignment.Itoperatesover
|     |     |     |     |     |     |     |     | a maximum | of  | four iterations, |     | progressively |     | improving | the |
| --- | --- | --- | --- | --- | --- | --- | --- | --------- | --- | ---------------- | --- | ------------- | --- | --------- | --- |
fullyandlogicallyanswertheuserquestion.
|              |           |                 |          |             |     |           |     | Cypher         | queryby  | incorporating  |               | feedbackfrom |         | both       | seman- |
| ------------ | --------- | --------------- | -------- | ----------- | --- | --------- | --- | -------------- | -------- | -------------- | ------------- | ------------ | ------- | ---------- | ------ |
| • Incorrect: | the       | query           | executes | without     |     | error and | re- |                |          |                |               |              |         |            |        |
|              |           |                 |          |             |     |           |     | tic validation |          | and data-level | verification. |              | At      | each step, | the    |
| turns        | data, but | is semantically |          | misaligned, |     | logically |     |                |          |                |               |              |         |            |        |
|              |           |                 |          |             |     |           |     | system         | analyzes | execution      | outcomes,     |              | detects | logical    | flaws  |
flawed,orincomplete.
orschemamismatches,andgeneratestargetedcorrectionin-
• ErrororEmpty:thequeryeitherfailstoexecutedue
structions.TherefinementloopisdetailedinAlgorithm1.
toaruntimeerrororreturnsnoresults.
|     |     |     |     |     |     |     |     | IncorporatingGraphSchemaintoLLMPrompts. |     |     |     |     |     |     | The |
| --- | --- | --- | --- | --- | --- | --- | --- | --------------------------------------- | --- | --- | --- | --- | --- | --- | --- |
Thelastcasecommonlyarisesfrommisidentifiednamed
LLMisdata-informedsuchthatthegraphdatabaseschema
entities,overlyrestrictiveconditions,orinvalidtraversal
|     |     |     |     |     |     |     |     | is explicitly | incorporated |     | into | the system | prompt |     | of the |
| --- | --- | --- | --- | --- | --- | --- | --- | ------------- | ------------ | --- | ---- | ---------- | ------ | --- | ------ |
pathsinthegraphoftenduetoLLMhallucinations.
|     |     |     |     |     |     |     |     | Query Generator |     | agent. | We experimentally |     |     | observed | that |
| --- | --- | --- | --- | --- | --- | --- | --- | --------------- | --- | ------ | ----------------- | --- | --- | -------- | ---- |
4. Named Entity Extractor is an LLM-based component generation quality significantly improves when the schema
thatidentifieselementswithinthequerysuchasnodela- is presented in a format closely resembling actual Cypher
bels,property-valuepairs,andrelationshiptypesthatare query syntax, as this provides better structural grounding
susceptibletohallucination.Itsprimaryfunctionistode-
andimprovestoken-levelalignmentwithexpectedoutputs.
| compose | the query | to  | enable | subsequent | verification |     | of  |          |           |     |                |     |                 |     |       |
| ------- | --------- | --- | ------ | ---------- | ------------ | --- | --- | -------- | --------- | --- | -------------- | --- | --------------- | --- | ----- |
|         |           |     |        |            |              |     |     | For each | nodetype, |     | representative |     | attribute–value |     | exam- |
theirexistenceintheunderlyinggraphdata. ples are also provided to guide the generation of property-
5. Verification Module follows the Named Entity Extrac- based query conditions. Detailed listings of the node and
tor and for verifies the existence and correctness of the relationship schema used for the fictional character graph
extractedschemaelementsagainsttheactualgraphdata. from the CypherBench dataset (Feng, Papicchio, and Rah-
ThisisdonefirstprogrammaticallyviaauxiliaryCypher man2025)areincludedinAppendixA.

Figure2:Single-storeySampleHouseIFCmodel(xBIMTeam2024),firstutilizedforGraphRAG-basedinformationextraction
in (Iranmanesh, Saadany, and Vakaj 2025). Left: 3D representation of the building. Right: fragment illustrating the cross-
relations of IFC entities mapped into a labeled property graph, including spatial hierarchies, property sets, and quantitative
attributes.
Algorithm 1: Cypher query refinement with semantic vali- Experiments
dationandnamedentitiesverification
ExperimentalSetup
Input:UserquestionQ,nodesandrelationshipsschemaS
Output:ValidCypherqueryC andNLanswerA Datasets. We evaluate our Multi-Agent RAG system on
|     |     |     | a subset  | of the | CypherBench |     | benchmark |            | (Feng, | Papic-      |
| --- | --- | --- | --------- | ------ | ----------- | --- | --------- | ---------- | ------ | ----------- |
|     |     |     | chio, and | Rahman | 2025),      | a   | recently  | introduced |        | dataset for |
1: C ←GenerateQuery(Q,S)
|     |     |     | evaluating | question | answering |     | over | property | graphs | using |
| --- | --- | --- | ---------- | -------- | --------- | --- | ---- | -------- | ------ | ----- |
2: R←ExecuteQuery(C)
Cypher.CypherBenchincludesrealistic,large-scaleknowl-
3: E ←EvaluateQuery(Q,C,R)
4: t←1 //iterationcounter edgegraphsextractedfromWikidata,eachaccompaniedby
whileE ̸=Acceptandt≤4do asetofnaturallanguagequestionsalignedwiththeunderly-
| 5:  | status |     |     |     |     |     |     |     |     |     |
| --- | ------ | --- | --- | --- | --- | --- | --- | --- | --- | --- |
ingschemaandpubliclyavailablegraph.Fromthissuite,we
| 6:  | ifE =IllogicorIncompleteRthen |     |     |     |     |     |     |     |     |     |
| --- | ----------------------------- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
status selected five diverse graphs: art, flight accident, company,
|     | C ←GenerateQuery(Q,S,E | )   |     |     |     |     |     |     |     |     |
| --- | ---------------------- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
7: feedback geography,andfictionalcharacter toassessthegeneraliza-
| 8:  | elseifE status =ErrororEmptythen |     |     |     |     |     |     |     |     |     |
| --- | -------------------------------- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
tionabilityofouragenticpipelineacrossvarieddomains.
| 9:  | E ←ExtractNamedEntities(C) |         |             |        |     |             |            |         |            |           |
| --- | -------------------------- | ------- | ----------- | ------ | --- | ----------- | ---------- | ------- | ---------- | --------- |
|     | ent                        |         | For each    | graph, |     | we randomly |            | sampled |            | 150 ques- |
| 10: | V ←VerifyNamedEntities(E   | ,Graph) |             |        |     |             |            |         |            |           |
|     |                            | ent     | tion–answer | pairs  | to  | ensure      | a balanced |         | evaluation | across    |
11: //checkexistenceandsuggestreplacementsfor:
|     |     |     | domains. | These | graphs | exhibit | heterogeneous |     | schemas | and |
| --- | --- | --- | -------- | ----- | ------ | ------- | ------------- | --- | ------- | --- |
12: –Nodelabels for the geography graph, we additionally include our re-
| 13: | –Nodepropertyvalues |     |     |     |     |     |     |     |     |     |
| --- | ------------------- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
processedschemainAppendixAtoillustratehowstructured
| 14: | –Pairwiseedgepatterns |     |     |     |     |     |     |     |     |     |
| --- | --------------------- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
schemainformationwasincorporatedintotheQueryGener-
| 15: | I ←GenerateFixInstructions(V) |     |               |     |     |         |                |     |             |     |
| --- | ----------------------------- | --- | ------------- | --- | --- | ------- | -------------- | --- | ----------- | --- |
|     |                               |     | ator context. | To  | the | best of | our knowledge, |     | CypherBench |     |
| 16: | F ←AggregateFeedback(Q,E      | ,I) |               |     |     |         |                |     |             |     |
feedback istheonlylarge-scaletext-to-Cypherbenchmarkthatoffers
|     | C ←GenerateQuery(Q,S,F) |     |              |        |     |      |              |     |          |        |
| --- | ----------------------- | --- | ------------ | ------ | --- | ---- | ------------ | --- | -------- | ------ |
| 17: |                         |     | fully public | access | to  | both | multi-domain |     | property | graphs |
18: endif
|     |     |     | and text–to–Cypher |     | question–query |     |     | pairs | at scale | with 7.8 |
| --- | --- | --- | ------------------ | --- | -------------- | --- | --- | ----- | -------- | -------- |
19: t←t+1
millionentitiesand11subjectdomains.
20: R←ExecuteQuery(C)
Toevaluatethefeasibilityofourmulti-agentGraphRAG
21: E ←EvaluateQuery(Q,C,R)
pipelineinreal-worldengineeringscenarios,weadditionally
endwhile
| 22: |     |     | usedagraphderivedfromtheIndustryFoundationClasses |     |     |     |     |     |     |     |
| --- | --- | --- | ------------------------------------------------- | --- | --- | --- | --- | --- | --- | --- |
23: A←InterpretResult(Q,R)
(IFC)standarddatawidelyadoptedforbuildinginformation
24: returnA,C
|     |     |     | modeling    | (BIM)           | (Vanlande, |           | Nicolle,     | and       | Cruz 2008)     | in ar-    |
| --- | --- | --- | ----------- | --------------- | ---------- | --------- | ------------ | --------- | -------------- | --------- |
|     |     |     | chitecture, | engineering,    |            | and       | construction |           | (AEC).         | IFC data, |
|     |     |     | due to its  | object-oriented |            | structure |              | and typed | relationships, |           |
Implementation Details. The proposed Multi-Agent naturallymapstoalabeledpropertygraphmodel,makingit
GraphRAG system is implemented in Python 3.12 using well suited for Cypher-based reasoning for information in-
| theLangGraphframeworkforagentorchestrationandasyn- |     |     | quiry. |     |     |     |     |     |     |     |
| -------------------------------------------------- | --- | --- | ------ | --- | --- | --- | --- | --- | --- | --- |
chronousstatemanagement.Theunderlyinggraphdatabase We use the publicly available single-storey house IFC
is Memgraph (Memgraph Ltd. 2025), an in-memory, with model(xBIMTeam2024)werefertoastheSampleHouse
C++backed,open-sourcedgraphengineoptimizedforlow- anditscorrespondinggraphrepresentationfromthedataset
latency query execution. LLM agents are integrated via an introducedin(Iranmanesh,Saadany,andVakaj2025),which
APIwithOpenAI-compatibleinterface. includes10manuallycuratednaturallanguagequestionsof

|     |     |     |     | Gemini2.5Pro |     | GPT-4o(2024-11-20) |     | Qwen3Coder |     | GigaChat2MAX |     |     |
| --- | --- | --- | --- | ------------ | --- | ------------------ | --- | ---------- | --- | ------------ | --- | --- |
Dataset
|     |     |     |        | Single | Agentic | Single | Agentic | Single | Agentic | Single | Agentic |     |
| --- | --- | --- | ------ | ------ | ------- | ------ | ------- | ------ | ------- | ------ | ------- | --- |
|     | art |     | 55.70% |        | 63.33%  | 55.03% | 56.85%  | 32.00% | 51.33%  | 30.67% | 40.00%  |     |
flightaccident 82.67% 92.00% 78.00% 86.67% 74.00% 76.00% 67.33% 75.33%
company 59.33% 68.46% 46.00% 48.00% 30.67% 31.33% 25.50% 38.26%
geography 68.00% 76.35% 54.00% 63.09% 47.33% 56.00% 45.33% 54.67%
fictionalcharacter 69.33% 86.01% 47.33% 59.68% 44.67% 52.38% 37.33% 47.95%
Average 67.00% 77.23% 56.07% 62.86% 45.73% 53.40% 41.23% 51.24%
Table1:Accuracycomparisonbetweenlinear-passLLMbaselineandourmulti-agenttext-to-Cyphergenerationsystemacross
CypherBenchdomainsandmodels.
varying structural complexity. This evaluation setup allows line across all models and domains in the experiment.
us to demonstrate the applicability of our method beyond On average, the proposed agentic workflow yields notice-
open-domain knowledge graphs and into structured engi- able improvements: on average +10.23% for Gemini 2.5
neeringdatacontexts.Avisualizationofthesamplebuilding Pro, +6.79% for GPT-4o, +7.67% for Qwen3 Coder and
andIFCdatastructureisshowninFigure2. +10.01%forGigaChat2MAX.Theresultsindicatethatin-
corporatingiterativerefinement,verification,andsemantics-
| Baseline | and | Models. | We evaluate |     | our proposed | multi- |     |     |     |     |     |     |
| -------- | --- | ------- | ----------- | --- | ------------ | ------ | --- | --- | --- | --- | --- | --- |
syntaxfeedbackaggregationenhancesstructuredquerygen-
| agent | Cypher | generation | pipeline | against | a baseline | imple- |     |     |     |     |     |     |
| ----- | ------ | ---------- | -------- | ------- | ---------- | ------ | --- | --- | --- | --- | --- | --- |
erationcapabilitiesinLLM-basedinformationretrievalsys-
mented using four state-of-the-art LLM backbones: Gem- temsoverthepropertygraphs.
| ini 2.5 | Pro, | GPT-4o (2024-11-20), |     | GigaChat |     | 2 MAX, and |     |     |     |     |     |     |
| ------- | ---- | -------------------- | --- | -------- | --- | ---------- | --- | --- | --- | --- | --- | --- |
Qwen3 Coder. Each model is tested under two configura- Sample IFC data. Table in Appendix C presents the re-
tions: (i) “Single”, a linear-pass baseline where only the sultsofourworkflowusingGemini2.5Proonthearchitec-
Query Generator → Executor → Interpreter sequence per- turalSampleHouseIFCdataset,whichcontainstenground-
|     |     |     |     |     |     |     | truth | question–answer | pairs. | Following | the evaluation | pro- |
| --- | --- | --- | --- | --- | --- | --- | ----- | --------------- | ------ | --------- | -------------- | ---- |
formsthefullanswergenerationtaskwithoutiterativefeed-
|     |     |     |     |     |     |     | tocol | of (Iranmanesh, | Saadany, |     | and Vakaj 2025), | we re- |
| --- | --- | --- | --- | --- | --- | --- | ----- | --------------- | -------- | --- | ---------------- | ------ |
backbut(uptofourattemptsalsoallowed);and(ii)“Agen-
tic”,ourMulti-AgentGraphRAGsetup,inwhichthesame port all questions and answers in full. Their method and
model drives the proposed multi-agent workflow with dis- results are used as the baseline for comparison. Compared
tinct roles for evaluation, verification, and iterative Cypher to(Iranmanesh,Saadany,andVakaj2025),ourMulti-Agent
GraphRAGsystemcorrectlyanswersthelastthreequestions
queryrefinement.
|            |           |          |           |          |            |              | (previously | unanswered         |             | or answered | partially)        | and shows |
| ---------- | --------- | -------- | --------- | -------- | ---------- | ------------ | ----------- | ------------------ | ----------- | ----------- | ----------------- | --------- |
| Evaluation | Metrics.  | We       | report    | accuracy | as         | the percent- |             |                    |             |             |                   |           |
|            |           |          |           |          |            |              | the         | ability to express | uncertainty |             | (e.g., Question   | 2) and    |
| age of     | correctly | answered | questions |          | in natural | language     |             |                    |             |             |                   |           |
|            |           |          |           |          |            |              | grounding   | responses          | on          | the graph   | database contents | (e.g.,    |
form. Answer correctness is assessed using a reference- Questions7and8).
| based | evaluation | procedure, | where | a dedicated |     | LLM com- |     |     |     |     |     |     |
| ----- | ---------- | ---------- | ----- | ----------- | --- | -------- | --- | --- | --- | --- | --- | --- |
pares the generated natural language answer against the Discussionandlimitations
| given | in a form | of JSON | database | outcome |     | ground truth. |     |     |     |     |     |     |
| ----- | --------- | ------- | -------- | ------- | --- | ------------- | --- | --- | --- | --- | --- | --- |
Inthissection,weanalyzetheperformanceoftheproposed
| Following | the | LLM-as-a-judge |     | framework | (Tiwari | et al. |     |     |     |     |     |     |
| --------- | --- | -------------- | --- | --------- | ------- | ------ | --- | --- | --- | --- | --- | --- |
workflowbytracinghowitscomponentsprocessdata,make
2025),weemployGigaChat2MAXastheevaluationmodel
decisionsandrefineCypherqueryfromiterationtoiteration.
tojudgesemanticequivalencebetweentheanswers.Thisau-
Drawingonqualitativeanalysisofsystemtraces(seeexam-
tomatedevaluationapproachallowsconsistentandscalable
pleinAppendixB),wehighlightfactorscontributingtosuc-
evaluationacrossalltestedmodelsanddomains.Theprompt
cessfulquerygenerationandidentifyremaininglimitations.
| of a judge | LLM | apart from | instructions |     | contains | few-shot |     |     |     |     |     |     |
| ---------- | --- | ---------- | ------------ | --- | -------- | -------- | --- | --- | --- | --- | --- | --- |
Allexperimentaltracesarepubliclyavailabletogetherwith
examplesandavailableintheproject’srepository.
thesystem’scodeimplementation.
|     |     |     |     |     |     |     | The | effectiveness | of  | the Multi-Agent | GraphRAG | stems |
| --- | --- | --- | --- | --- | --- | --- | --- | ------------- | --- | --------------- | -------- | ----- |
ExperimentalResults
|     |     |     |     |     |     |     | from | several key | design | components. | First of | all, schema |
| --- | --- | --- | --- | --- | --- | --- | ---- | ----------- | ------ | ----------- | -------- | ----------- |
CypherBench dataset. Table 1 presents the accuracy re- validation and query names normalization play a crucial
sults following LLM-as-a-judge metric across five selected role. Database-grounded feedback enables correction of
CypherBench dataset domains for four foundation models structural errors such as misused relationship directions or
inbothsingle-pass(withoutiterativerefinement)andmulti- types,whileentityverificationmitigatesLLMhallucinations
agent settings. The final row reports the average perfor- by enforcing consistency with actual graph database con-
mance across all evaluated datasets. The pipeline was exe- tent. For example, when the system generates a query on
cuted once per dataset graph to obtain accuracy results, al- employeesandtheirmanagers,database-informedfeedback
lowinguptofourrefinementattemptsperquery. pushescorrectrelationshiptraversal(e.g.,fromemployeeto
According to these results, Multi-Agent GraphRAG manager via Reports to relationship), while entity veri-
pipelineconsistentlyoutperformsthelinear-passLLMbase- fication ensures that department names or employee iden-

tifiers match actual entries via auxiliary database queries. structured querying. Furthermore, while previous systems
Together, they support multi-hop reasoning and allow the often rely on static schemas, our refinement loop dynami-
systemtoiterativelyconvergetoschema-compliantandex- cally interacts with the database through auxiliary Cypher
ecutablequeries. queries, enabling more adaptive and context-aware correc-
| The workflow |     | also | benefits | from reformulating |     | Cypher’s |     | tionstrategies. |     |     |     |     |     |     |
| ------------ | --- | ---- | -------- | ------------------ | --- | -------- | --- | --------------- | --- | --- | --- | --- | --- | --- |
strict comparisons into explicit value retrieval. Rather than Thesesystemsshowpromiseasnaturalinterfacestocom-
relying on binary equality checks that may yield empty plex domain-specific data. In our study, we demonstrated
or ambiguous results, returning relevant property values performance on IFC (Industry Foundation Classes) sample
for each entity allows it to infer the answer more trans- data – a widely adopted format for representing buildings
parently. For instance, when asked whether two characters in the AEC (Architecture, Engineering, and Construction)
share the same creator, the system first attempted a direct sector,highlightingthevalueofsuchpipelinesforenabling
equality check (c1.creator = c2.creator), which simplifiedaccesstocomplexstructuredtechnicaldata.
returned nothing due to a mismatch. A subsequent refor- Future work includes extending this approach to multi-
mulation MATCH (c:Character) WHERE c.name IN turndialoguescenarios,incorporatingexplicitsubgoalplan-
["Morbius, the Living Vampire", "Giganto"] ning for compositional queries, and developing larger
RETURN c.name, c.creator explicitly retrieves each domain-specificdatasets,particularlyforIFC-linkedCypher
character’s creator, avoiding empty results and making the queries, to support the adoption of AI-driven solutions in
comparisonobservableintheoutput.
digitalconstructionandoperation.
Despitethesestrengths,severallimitationsremain,which
we outline below based on failure cases observed in the References
traces.Oneobservedlimitationisthedifficultyinhandling
|               |     |         |           |              |     |        |      | Angles,R.2018. |     | ThePropertyGraphDatabaseModel. |     |     |     | In  |
| ------------- | --- | ------- | --------- | ------------ | --- | ------ | ---- | -------------- | --- | ------------------------------ | --- | --- | --- | --- |
| compositional |     | queries | involving | disjunctions |     | (e.g., | ”Who |                |     |                                |     |     |     |     |
aremarriedtoCerseiLannisterorhaveCassanaBaratheon AlbertoMendelzonWorkshoponFoundationsofDataMan-
agement.
| as their | mother?”, | which | requires | the | union | of two | struc- |     |     |     |     |     |     |     |
| -------- | --------- | ----- | -------- | --- | ----- | ------ | ------ | --- | --- | --- | --- | --- | --- | --- |
turallydistinctsubqueries)andsymmetricrelationships(e.g. Angles, R.; Bonifati, A.; Garc´ıa, R.; and Vrgocˇ, D. 2024.
(:Character)-[:hasSpouse]-(other:Character), Path-based Algebraic Foundations of Graph Query Lan-
whichcanmatchfromeithersideandthereforecomplicates guages. arXiv:2407.04823.
| schema validation |     | and | query | formulation) | even | with | multi- |     |     |     |     |     |     |     |
| ----------------- | --- | --- | ----- | ------------ | ---- | ---- | ------ | --- | --- | --- | --- | --- | --- | --- |
Bachmann,M.2024.RapidFuzz:FuzzyStringMatchingfor
step feedback. Addressing these cases may require explicit Python. https://rapidfuzz.github.io/RapidFuzz/index.html.
queryplanningorintermediatesymbolicrepresentationsof Accessed:2025-07-30.
queryintent.
|                 |     |          |     |      |           |      |        | Chatterjee,J.;andDethlefs,N.2022. |                 |     |          | AutomatedQuestion- |               |     |
| --------------- | --- | -------- | --- | ---- | --------- | ---- | ------ | --------------------------------- | --------------- | --- | -------- | ------------------ | ------------- | --- |
| The Multi-Agent |     | GraphRAG |     | also | struggles | with | multi- |                                   |                 |     |          |                    |               |     |
|                 |     |          |     |      |           |      |        | Answering                         | for Interactive |     | Decision | Support            | in Operations |     |
intentquestionsthatrequiredecomposingandaligningdis-
|     |     |     |     |     |     |     |     | andMaintenanceofWindTurbines. |     |     |     | IEEEAccess. |     |     |
| --- | --- | --- | --- | --- | --- | --- | --- | ----------------------------- | --- | --- | --- | ----------- | --- | --- |
tinctsubgoalssuchase.g.listingchildrenandcountingtheir
|     |     |     |     |     |     |     |     | Donkers,A.;Yang,D.;andBaken,N.2020. |     |     |     |     | Linkeddatafor |     |
| --- | --- | --- | --- | --- | --- | --- | --- | ----------------------------------- | --- | --- | --- | --- | ------------- | --- |
descendants(inCypherBench’sfictionalcharacter)leading
smarthomes:comparingRDFandlabeledpropertygraphs.
tosemanticconflationandmisalignedanswerstructure.This
| highlights | a limitation |     | in handling |     | compositional |     | queries | InLDAC. |     |     |     |     |     |     |
| ---------- | ------------ | --- | ----------- | --- | ------------- | --- | ------- | ------- | --- | --- | --- | --- | --- | --- |
where sub-intents must be separated and resolved indepen- Edge,D.;Trinh,H.;Cheng,N.;Bradley,J.;Chao,A.;Mody,
| dently. |     |     |     |     |     |     |     | A.;Truitt,S.;Metropolitansky,D.;Ness,R.O.;andLarson, |     |     |     |     |     |     |
| ------- | --- | --- | --- | --- | --- | --- | --- | ---------------------------------------------------- | --- | --- | --- | --- | --- | --- |
Thesefindingssuggestthatthesystem’ssuccessistiedto J.2025. FromLocaltoGlobal:AGraphRAGApproachto
itsabilitytointegratedatabase-awareverification,semantic- Query-FocusedSummarization. arXiv:2404.16130.
| syntactic        | feedback, | and              | iterative | refinement.  |        | At the       | same     |                             |     |                   |         |                   |               |     |
| ---------------- | --------- | ---------------- | --------- | ------------ | ------ | ------------ | -------- | --------------------------- | --- | ----------------- | ------- | ----------------- | ------------- | --- |
|                  |           |                  |           |              |        |              |          | Feng, Y.; Papicchio,        |     | S.; and           | Rahman, | S.                | 2025. Cypher- |     |
| time, addressing |           | the remaining    |           | limitations, |        | particularly | for      |                             |     |                   |         |                   |               |     |
|                  |           |                  |           |              |        |              |          | Bench: Towards              |     | Precise Retrieval |         | over Full-scale   | Modern        |     |
| compositional    |           | and structurally |           | complex      | Cypher |              | queries, |                             |     |                   |         |                   |               |     |
|                  |           |                  |           |              |        |              |          | KnowledgeGraphsintheLLMEra. |     |                   |         | arXiv:2412.18702. |               |     |
opensawayforfutureimprovementsinagenticquerygen-
Francis,N.;Green,A.;Guagliardo,P.;Libkin,L.;Lindaaker,
erationoverPLGgraphs.
T.;Marsault,V.;Plantikow,S.;Rydberg,M.;Selmer,P.;and
|     |     |     |     |     |     |     |     | Taylor, A. | 2018. | Cypher: | An evolving | query | language | for |
| --- | --- | --- | --- | --- | --- | --- | --- | ---------- | ----- | ------- | ----------- | ----- | -------- | --- |
Conclusion
|              |     |                 |     |          |     |        |     | property graphs. |     | In Proceedings | of  | the 2018 | international |     |
| ------------ | --- | --------------- | --- | -------- | --- | ------ | --- | ---------------- | --- | -------------- | --- | -------- | ------------- | --- |
| We presented |     | the Multi-Agent |     | GraphRAG |     | system | for |                  |     |                |     |          |               |     |
conferenceonmanagementofdata,1433–1445.
| text-to-Cypher |     | question | answering |     | over | property | graph |     |     |     |     |     |     |     |
| -------------- | --- | -------- | --------- | --- | ---- | -------- | ----- | --- | --- | --- | --- | --- | --- | --- |
databases. Our approach combines modular LLM-agentic Gao, J.; Zou, X.; Ai, Y.; Li, D.; Niu, Y.; Qi, B.; and
componentsforquerygeneration,queryentitiesverification, Liu, J. 2025. Graph Counselor: Adaptive Graph Explo-
|     |     |     |     |     |     |     |     | ration via Multi-Agent |     | Synergy | to  | Enhance | LLM Reason- |     |
| --- | --- | --- | --- | --- | --- | --- | --- | ---------------------- | --- | ------- | --- | ------- | ----------- | --- |
execution,andfeedbackaggregationintoaniterativerefine-
ing. arXiv:2506.03939.
| ment loop. | Experimental |     | results | across | CypherBench |     | and |     |     |     |     |     |     |     |
| ---------- | ------------ | --- | ------- | ------ | ----------- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
IFC-deriveddatasetsdemonstratethatthisdesignimproves Guo, A.; Li, X.; Xiao, G.; Tan, Z.; and Zhao, X. 2022.
query accuracy and robustness compared to existing LLM Spcql:Asemanticparsingdatasetforconvertingnaturallan-
baselines. guage into cypher. In Proceedings of the 31st ACM Inter-
UnlikepriorworkfocusedprimarilyonNeo4j,oursystem nationalConferenceonInformation&KnowledgeManage-
targetsMemgraph,expandingthelandscapeofLLM-based ment,3973–3977.

Han, H.; Wang, Y.; Shomer, H.; Guo, K.; Ding, J.; Lei, Y.; McAleese, N.; Pokorny, R. M.; Uribe, J. F. C.; Nitishin-
Halappanavar, M.; Rossi, R. A.; Mukherjee, S.; Tang, X.; skaya, E.; Trebacz, M.; and Leike, J. 2024. LLM Critics
He, Q.; Hua, Z.; Long, B.; Zhao, T.; Shah, N.; Javari, A.; HelpCatchLLMBugs. arXiv:2407.00215.
Xia,Y.;andTang,J.2025.Retrieval-AugmentedGeneration Memgraph Ltd. 2025. Memgraph Database. https://
| withGraphs(GraphRAG). |     |     | arXiv:2501.00309. |     |     |     |               |                      |     |     |     |     |     |
| --------------------- | --- | --- | ----------------- | --- | --- | --- | ------------- | -------------------- | --- | --- | --- | --- | --- |
|                       |     |     |                   |     |     |     | memgraph.com. | Accessed:2025-07-31. |     |     |     |     |     |
Hornsteiner,M.;Kreussel,M.;Steindl,C.;Ebner,F.;Empl, Peng,B.;Zhu,Y.;Liu,Y.;Bo,X.;Shi,H.;Hong,C.;Zhang,
| P.; and | Scho¨nig, | S. 2024. | Real-time | text-to-cypher |     | query |                    |                                 |     |     |     |     |     |
| ------- | --------- | -------- | --------- | -------------- | --- | ----- | ------------------ | ------------------------------- | --- | --- | --- | --- | --- |
|         |           |          |           |                |     |       | Y.;andTang,S.2024. | GraphRetrieval-AugmentedGenera- |     |     |     |     |     |
generationwithlargelanguagemodelsforgraphdatabases.
|     |     |     |     |     |     |     | tion:ASurvey. | arXiv:2408.08921. |     |     |     |     |     |
| --- | --- | --- | --- | --- | --- | --- | ------------- | ----------------- | --- | --- | --- | --- | --- |
FutureInternet,16(12):438.
|             |     |          |         |        |          |      | Pourreza, | M.; Li, H.;     | Sun, R.; | Chung, | Y.;    | Talaei, | S.;   |
| ----------- | --- | -------- | ------- | ------ | -------- | ---- | --------- | --------------- | -------- | ------ | ------ | ------- | ----- |
| Iranmanesh, | S.; | Saadany, | H.; and | Vakaj, | E. 2025. | LLM- |           |                 |          |        |        |         |       |
|             |     |          |         |        |          |      | Kakkar,   | G. T.; Gan, Y.; | Saberi,  | A.;    | Ozcan, | F.; and | Arik, |
assistedGraph-RAGInformationExtractionfromIFCData.
|     |     |     |     |     |     |     | S. O. 2024. | CHASE-SQL: |     | Multi-Path | Reasoning |     | and |
| --- | --- | --- | --- | --- | --- | --- | ----------- | ---------- | --- | ---------- | --------- | --- | --- |
arXiv:2504.16813. Preference Optimized Candidate Selection in Text-to-SQL.
ISO/IEC.2024. ISO/IEC39075:2024Informationtechnol- arXiv:2410.01943.
ogy–Databaselanguages–GraphQueryLanguage(GQL). Qu, Y.; Zhang, T.; Garg, N.; and Kumar, A. 2024. Recur-
TechnicalReportISO/IEC39075:2024,ISO/IEC. Standard. siveintrospection:Teachinglanguagemodelagentshowto
Jiang,J.;Zhou,K.;Zhao,W.X.;Song,Y.;Zhu,C.;Zhu,H.; self-improve. Advances in Neural Information Processing
andWen,J.-R.2024. KG-Agent:AnEfficientAutonomous Systems,37:55249–55285.
AgentFrameworkforComplexReasoningoverKnowledge
|     |     |     |     |     |     |     | Rubin, O.; | and Berant, | J.  | 2021. | SmBoP: |     | Semi- |
| --- | --- | --- | --- | --- | --- | --- | ---------- | ----------- | --- | ----- | ------ | --- | ----- |
Graph. arXiv:2402.11163.
|     |     |     |     |     |     |     | autoregressive | Bottom-up |     | Semantic |     |     | Parsing. |
| --- | --- | --- | --- | --- | --- | --- | -------------- | --------- | --- | -------- | --- | --- | -------- |
Jiang, J.; Zhou, K.; Zhao, W. X.; and Wen, J.-R. 2023. arXiv:2010.12412.
| UniKGQA:          | Unified  | Retrieval | and          | Reasoning |     | for Solving |                           |                                        |                               |     |          |     |         |
| ----------------- | -------- | --------- | ------------ | --------- | --- | ----------- | ------------------------- | -------------------------------------- | ----------------------------- | --- | -------- | --- | ------- |
|                   |          |           |              |           |     |             | Solar-Lezama,A.2009.      |                                        | Thesketchingapproachtoprogram |     |          |     |         |
| Multi-hop         | Question | Answering | Over         | Knowledge |     | Graph.      |                           |                                        |                               |     |          |     |         |
|                   |          |           |              |           |     |             | synthesis.                | InAsiansymposiumonprogramminglanguages |                               |     |          |     |         |
| arXiv:2212.00959. |          |           |              |           |     |             | andsystems,4–13.Springer. |                                        |                               |     |          |     |         |
| Jin, B.;          | Xie, C.; | Zhang,    | J.; Roy, K.; | Zhang,    | Y.; | Li, Z.; Li, |                           |                                        |                               |     |          |     |         |
|                   |          |           |              |           |     |             | Tiwari, A.;               | Malay, S. K.                           | R.; Yadav,                    | V.; | Hashemi, |     | M.; and |
R.;Tang,X.;Wang,S.;Meng,Y.;andHan,J.2024. Graph Madhusudhan,S.T.2025. Auto-Cypher:ImprovingLLMs
Chain-of-Thought:AugmentingLargeLanguageModelsby on Cypher generation via LLM-supervised generation-
| ReasoningonGraphs. |           | InKu,L.-W.;Martins,A.;andSriku- |        |         |        |          |                        |              |                   |       |          |     |         |
| ------------------ | --------- | ------------------------------- | ------ | ------- | ------ | -------- | ---------------------- | ------------ | ----------------- | ----- | -------- | --- | ------- |
|                    |           |                                 |        |         |        |          | verificationframework. |              | arXiv:2412.12612. |       |          |     |         |
| mar, V.,           | eds., The | 62nd                            | Annual | Meeting | of the | Associa- |                        |              |                   |       |          |     |         |
|                    |           |                                 |        |         |        |          | Vanlande,              | R.; Nicolle, | C.; and           | Cruz, | C. 2008. |     | IFC and |
tionforComputationalLinguistics,ProceedingsoftheAn-
buildinglifecyclemanagement.Automationinconstruction,
nualMeetingoftheAssociationforComputationalLinguis-
18(1):70–78.
| tics, 163–184. | Association |     | for Computational |     |     | Linguistics |     |     |     |     |     |     |     |
| -------------- | ----------- | --- | ----------------- | --- | --- | ----------- | --- | --- | --- | --- | --- | --- | --- |
(ACL). PublisherCopyright:©2024AssociationforCom- Walsh,B.;Mohamed,S.K.;andNova´cˇek,V.2020. BioKG:
putationalLinguistics.;Findingsofthe62ndAnnualMeet- AKnowledgeGraphforRelationalLearningOnBiological
ing of the Association for Computational Linguistics, ACL Data. Proceedings of the 29th ACM International Confer-
enceonInformation&KnowledgeManagement.
2024;Conferencedate:11-08-2024Through16-08-2024.
Li, B.; Zhang, J.; Fan, J.; Xu, Y.; Chen, C.; Tang, N.; and Wang,B.;Ren,C.;Yang,J.;Liang,X.;Bai,J.;Chai,L.;Yan,
|         |       |            |           |             |     |       | Z.;Zhang,Q.-W.;Yin,D.;Sun,X.;andLi,Z.2025. |     |     |     |     |     | MAC- |
| ------- | ----- | ---------- | --------- | ----------- | --- | ----- | ------------------------------------------ | --- | --- | --- | --- | --- | ---- |
| Luo, Y. | 2025. | Alpha-SQL: | Zero-Shot | Text-to-SQL |     | using |                                            |     |     |     |     |     |      |
SQL:AMulti-AgentCollaborativeFrameworkforText-to-
| MonteCarloTreeSearch. |     |     | arXiv:2502.17248. |     |     |     |     |     |     |     |     |     |     |
| --------------------- | --- | --- | ----------------- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
SQL. arXiv:2312.11242.
| Li,H.;Zhang,J.;Li,C.;andChen,H.2023a. |     |     |     |     | Resdsql:De- |     |           |                |              |     |         |             |     |
| ------------------------------------- | --- | --- | --- | --- | ----------- | --- | --------- | -------------- | ------------ | --- | ------- | ----------- | --- |
|                                       |     |     |     |     |             |     | Wang, B.; | Shin, R.; Liu, | X.; Polozov, |     | O.; and | Richardson, |     |
couplingschemalinkingandskeletonparsingfortext-to-sql.
M.2021. RAT-SQL:Relation-AwareSchemaEncodingand
InProceedingsoftheAAAIConferenceonArtificialIntelli-
gence,volume37,13067–13075. LinkingforText-to-SQLParsers. arXiv:1911.04942.
|             |         |          |          |         |     |           | xBIM Team. | 2024. SampleHouse4.ifc: |     |     | Example | Building |     |
| ----------- | ------- | -------- | -------- | ------- | --- | --------- | ---------- | ----------------------- | --- | --- | ------- | -------- | --- |
| Li, J.; Li, | Y.; Li, | G.; Jin, | Z.; Hao, | Y.; and | Hu, | X. 2023b. |            |                         |     |     |         |          |     |
Skcoder:Asketch-basedapproachforautomaticcodegen- Model in IFC Format. https://raw.githubusercontent.
eration. In2023IEEE/ACM45thInternationalConference com/xBimTeam/XbimEssentials/refs/heads/master/Tests/
|     |     |     |     |     |     |     | TestFiles/SampleHouse4.ifc. |     | Accessed:2025-07-31. |     |     |     |     |
| --- | --- | --- | --- | --- | --- | --- | --------------------------- | --- | -------------------- | --- | --- | --- | --- |
onSoftwareEngineering(ICSE),2124–2135.IEEE.
Luo,H.;E,H.;Tang,Z.;Peng,S.;Guo,Y.;Zhang,W.;Ma, Xu, X.; Liu, C.; and Song, D. 2017. SQLNet: Generating
|                 |           |     |                        |      |         |            | Structured         | Queries From      | Natural | Language |     | Without | Rein- |
| --------------- | --------- | --- | ---------------------- | ---- | ------- | ---------- | ------------------ | ----------------- | ------- | -------- | --- | ------- | ----- |
| C.; Dong,       | G.; Song, | M.; | Lin, W.;               | Zhu, | Y.; and | Luu, A. T. |                    |                   |         |          |     |         |       |
|                 |           |     |                        |      |         |            | forcementLearning. | arXiv:1711.04436. |         |          |     |         |       |
| 2024. ChatKBQA: |           | A   | Generate-then-Retrieve |      |         | Framework  |                    |                   |         |          |     |         |       |
for Knowledge Base Question Answering with Fine-tuned Yang, R.; Ye, F.; Li, J.; Yuan, S.; Zhang, Y.; Tu, Z.; Li,
LargeLanguageModels. InFindingsoftheAssociationfor X.; and Yang, D. 2025. The Lighthouse of Language:
ComputationalLinguisticsACL2024,2039–2056.Associa- EnhancingLLMAgentsviaCritique-GuidedImprovement.
| tionforComputationalLinguistics. |     |     |     |     |     |     | arXiv:2503.16024. |     |     |     |     |     |     |
| -------------------------------- | --- | --- | --- | --- | --- | --- | ----------------- | --- | --- | --- | --- | --- | --- |
Mack,D.;andJefferson,A.2018. CLEVRgraph:Adataset Yu, T.; Li, Z.; Zhang, Z.; Zhang, R.; and Radev, D. 2018a.
forgraphquestionanswering. https://github.com/Octavian- TypeSQL: Knowledge-based Type-Aware Neural Text-to-
ai/clevr-graph. Accessed:2025-07-29. SQLGeneration. arXiv:1804.09769.

| Yu, T.; Yasunaga,    | M.; Yang,                   | K.; Zhang, R.; Wang, | D.; Li, |
| -------------------- | --------------------------- | -------------------- | ------- |
| Z.;andRadev,D.2018b. | SyntaxSQLNet:SyntaxTreeNet- |                      |         |
| works for Complex    | and Cross-DomainText-to-SQL |                      | Task.   |
arXiv:1810.05237.
| Zhong,V.;Xiong,C.;andSocher,R.2017. |     | Seq2SQL:Gen- |     |
| ----------------------------------- | --- | ------------ | --- |
eratingStructuredQueriesfromNaturalLanguageusingRe-
| inforcementLearning. | arXiv:1709.00103. |     |     |
| -------------------- | ----------------- | --- | --- |

AppendixA Listing 2: Example relationships schema from the fictional
charactergraphinCypherBench
| The | listings | below | provide | example |     | schemas | used to guide |     |
| --- | -------- | ----- | ------- | ------- | --- | ------- | ------------- | --- |
theQueryGeneratoragentduringCypherquerygeneration. Type: basedIn
They include representative node and relationship defini- - (:Organization)-[:basedIn]->(:Location)
| tions | for | the fictional |     | character | graph | in  | the CypherBench |     |
| ----- | --- | ------------- | --- | --------- | ----- | --- | --------------- | --- |
Type: bornIn
| dataset | (Feng, |     | Papicchio, | and | Rahman | 2025), | note that the |     |
| ------- | ------ | --- | ---------- | --- | ------ | ------ | ------------- | --- |
- (:Character)-[:bornIn]->(:Location)
schemasareformattedtocloselyresembleCyphersyntax.
Type: diedIn
Listing 1: Example node schema with properties and sam- - (:Character)-[:diedIn]->(:Location)
| pled         | values | from | the | fictional | character |     | graph in Cypher- |                    |
| ------------ | ------ | ---- | --- | --------- | --------- | --- | ---------------- | ------------------ |
| Benchdataset |        |      |     |           |           |     |                  | Type: fromUniverse |
Each node type includes properties - (:Character)-[:fromUniverse]->
|     | hierarchy |     | divided |     | by ’.’ | and | sampled | (:FictionalUniverse) |
| --- | --------- | --- | ------- | --- | ------ | --- | ------- | -------------------- |
examples of each property values. - (:Organization)-[:fromUniverse]->
(:FictionalUniverse)
|     | Node        | Type: | Character |     |     |     |     |                 |
| --- | ----------- | ----- | --------- | --- | --- | --- | --- | --------------- |
|     | Properties: |       |           |     |     |     |     | Type: hasFather |
.aliases: "Ibuki Suika" - (:Character)-[:hasFather]->(:Character)
|     | .birth_name:             |     |     | Thomas | Merlyn |           |     |                 |
| --- | ------------------------ | --- | --- | ------ | ------ | --------- | --- | --------------- |
|     | .country_of_citizenship: |     |     |        |        | "Denmark" |     | Type: hasMother |
.creator: Ake Holmberg - (:Character)-[:hasMother]->(:Character)
|     | .description: |     |       | adventure |     | time | character |                 |
| --- | ------------- | --- | ----- | --------- | --- | ---- | --------- | --------------- |
|     | .gender:      |     | trans | woman     |     |      |           | Type: hasSpouse |
.name: Thunderbolt (DC Comics) - (:Character)-[:hasSpouse]->(:Character)
|     | .occupation: |     |     | "prophet, |     | psychic" |     |     |
| --- | ------------ | --- | --- | --------- | --- | -------- | --- | --- |
Type: hasStudent
Node Type: FictionalUniverse - (:Character)-[:hasStudent]->(:Character)
Properties:
|     | .aliases: |     | "SoD | universe" |     |     |     | Type: killedBy |
| --- | --------- | --- | ---- | --------- | --- | --- | --- | -------------- |
.copyright_holder: Sony Group - (:Character)-[:killedBy]->(:Character)
|     | .creator:        |               | CD        | Projekt        | RED     |           |           |                              |
| --- | ---------------- | ------------- | --------- | -------------- | ------- | --------- | --------- | ---------------------------- |
|     | .description:    |               |           | self-contained |         |           | narrative | Type: memberOf               |
|     |                  | universe      |           | of the         | SCP     | web-based |           | - (:Character)-[:memberOf]-> |
|     |                  | collaborative |           |                | writing | project   |           | (:Organization)              |
|     | .inception_year: |               |           |                | 1999    |           |           |                              |
|     | .name:           |               | The Black |                | Hole    | universe  |           |                              |
|     | Node             | Type:         | Location  |                |         |           |           |                              |
Properties:
|     | .aliases:     |        | "Jiangzhou   |         | Fu"  |       |     |     |
| --- | ------------- | ------ | ------------ | ------- | ---- | ----- | --- | --- |
|     | .description: |        |              | Klingon |      | penal |     |     |
|     |               | colony | in           | Star    | Trek |       |     |     |
|     | .name:        |        | Erui         |         |      |       |     |     |
|     | Node          | Type:  | Organization |         |      |       |     |     |
Properties:
|     | .aliases:     |     | "Neo    | Team        | Rocket" |       |     |     |
| --- | ------------- | --- | ------- | ----------- | ------- | ----- | --- | --- |
|     | .description: |     |         | fictional   |         | tribe |     |     |
|     |               | in  | Far Cry | 3           |         |       |     |     |
|     | .name:        |     | Wayne   | Enterprises |         |       |     |     |

|     |     |     | AppendixB |     |     |     |     | VerificationModule:QueryEntitiesExtractor |     |     |     |
| --- | --- | --- | --------- | --- | --- | --- | --- | ----------------------------------------- | --- | --- | --- |
Extractedentities:
{
| An  | exampletrace | ofthe | proposedMulti-Agent |     |     |     | GraphRAG |                |     |     |     |
| --- | ------------ | ----- | ------------------- | --- | --- | --- | -------- | -------------- | --- | --- | --- |
|     |              |       |                     |     |     |     |          | "node_labels": |     | [   |     |
pipleline’s question-answering process for a question from "Character"
| thefictionalcharactergraphinCypherBench(Feng,Papic- |     |     |     |     |     |     |     | ],  |     |     |     |
| --------------------------------------------------- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
chio,andRahman2025)datasetisshownbelow.Theoutput "node_property_values": [[
from the Query Entities Checker is simplified for conve- "Character",
nientvisualinspectionintheactualpipelineitreturnsresults "name",
"corlys velaryon"
inastructuredJSONformat.
],[
| Q:HowmanycharactershaveCorlysVelaryonastheirfa- |     |     |     |     |     |     |     |     | "Character", |     |     |
| ----------------------------------------------- | --- | --- | --- | --- | --- | --- | --- | --- | ------------ | --- | --- |
| theroraremarriedtoDaemonTargaryen?              |     |     |     |     |     |     |     |     | "name",      |     |     |
"daemon targaryen"
QueryGenerator
]
| MATCH | (father:Character),        |     |            |     |     |     |     | ],                             |              |     |     |
| ----- | -------------------------- | --- | ---------- | --- | --- | --- | --- | ------------------------------ | ------------ | --- | --- |
|       | (spouse:Character)         |     |            |     |     |     |     | "pairwise_relationships":      |              |     | [   |
| WHERE | toLower(father.name)       |     |            |     | =   |     |     | "(:Character)-[:hasFather]->(: |              |     |     |
|       | ’corlys                    |     | velaryon’  |     |     |     |     |                                | Character)", |     |     |
| AND   | toLower(spouse.name)       |     |            |     | =   |     |     | "(:Character)-[:hasSpouse]->(: |              |     |     |
|       | ’daemon                    |     | targaryen’ |     |     |     |     |                                | Character)"  |     |     |
| MATCH | (c:Character)              |     |            |     |     |     |     | ]                              |              |     |     |
| WHERE | (c)-[:hasFather]->(father) |     |            |     |     |     |     | }                              |              |     |     |
OR (c)-[:hasSpouse]-(spouse)
| RETURN | count(DISTINCT |     |     | c)  |     |     |     |     |     |     |     |
| ------ | -------------- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
VerificationModule:QueryEntitiesChecker
|     |     |     |     |     |     |     |     | Node labels | verification | result: |     |
| --- | --- | --- | --- | --- | --- | --- | --- | ----------- | ------------ | ------- | --- |
GraphDBExecutor
------------------------------
| Memgraphreturnedtheexception: |                  |     |     |      |            |     |     | null |     |     |     |
| ----------------------------- | ---------------- | --- | --- | ---- | ---------- | --- | --- | ---- | --- | --- | --- |
| Not                           | yet implemented: |     |     | atom | expression |     |     |      |     |     |     |
(c)-[:hasFather]->(father). Nodes properties verification results:
Try to rewrite the query by using OPTIONAL ------------------------------------
|                         | MATCH,    | WITH | and      | WHERE | clauses. |     |     | Node label:   | "Character"   |              |            |
| ----------------------- | --------- | ---- | -------- | ----- | -------- | --- | --- | ------------- | ------------- | ------------ | ---------- |
| (Query                  | execution |      | attempts |       | made:    | 1)  |     |               |               |              |            |
|                         |           |      |          |       |          |     |     | Node property | value         | used in      | the query: |
| QueryEvaluator          |           |      |          |       |          |     |     | "corlys       | velaryon"     |              |            |
| Evaluation:Errororempty |           |      |          |       |          |     |     | Suggested     | node property | corrections: |            |
|                         |           |      |          |       |          |     |     | Property:     | "Corlys       | Velaryon"    |            |
Feedback:
|     |     |     |     |     |     |     |     | Levenstein | similarity | score: | 86.66 |
| --- | --- | --- | --- | --- | --- | --- | --- | ---------- | ---------- | ------ | ----- |
Thequeryfailedbecauseitusesapatternexpression,such
|        |                             |      |        |       |               |          |           | Property:  | "Lucerys   | Velaryon" |       |
| ------ | --------------------------- | ---- | ------ | ----- | ------------- | -------- | --------- | ---------- | ---------- | --------- | ----- |
| as     | (c)-[:hasFather]->(father), |      |        |       |               | directly | inside a  |            |            |           |       |
|        |                             |      |        |       |               |          |           | Levenstein | similarity | score:    | 77.41 |
| WHERE  | clause.                     | This | syntax | is    | not supported |          | by Mem-   |            |            |           |       |
| graph, | as indicated                |      | by the | error | message.      | To       | check for |            |            |           |       |
|        |                             |      |        |       |               |          |           | Property:  | "Jacaerys  | Velaryon" |       |
theexistenceofarelationshippattern,itmustbewrapped
|     |                 |     |           |     |          |        |            | Levenstein | similarity   | score:   | 75.0         |
| --- | --------------- | --- | --------- | --- | -------- | ------ | ---------- | ---------- | ------------ | -------- | ------------ |
| in  | the EXISTS()    |     | function. | The | query    | should | be rewrit- |            |              |          |              |
| ten | to use OPTIONAL |     | MATCH     | or  | separate | MATCH  | clauses    |            |              |          |              |
|     |                 |     |           |     |          |        |            | Other      | semantically | relevant | suggestions: |
|     |                 |     |           |     |          |        |            | "Laenor    | Velaryon",   |          |              |
withWITHtocombinetheresults,whichisamorerobust
|     |     |     |     |     |     |     |     | "Laena | Velaryon", |     |     |
| --- | --- | --- | --- | --- | --- | --- | --- | ------ | ---------- | --- | --- |
pattern.
|             |     |     |     |     |     |     |     | "Jacaerys   | Velaryon"   |     |     |
| ----------- | --- | --- | --- | --- | --- | --- | --- | ----------- | ----------- | --- | --- |
| Forexample: |     |     |     |     |     |     |     | ---         |             |     |     |
|             |     |     |     |     |     |     |     | Node label: | "Character" |     |     |
MATCH (child:Character)-[:hasFather]->(f:
Character)
|       |                 |     |     |     |          |           |     | Node property | value      | used in | the query: |
| ----- | --------------- | --- | --- | --- | -------- | --------- | --- | ------------- | ---------- | ------- | ---------- |
| WHERE | toLower(f.name) |     |     | =   | ’corlys  | velaryon’ |     |               |            |         |            |
|       |                 |     |     |     |          |           |     | "daemon       | targaryen" |         |            |
| WITH  | COLLECT(child)  |     |     | AS  | children | MATCH     |     |               |            |         |            |
(spouse_char:Character)-[:hasSpouse]-(s:
|     |     |     |     |     |     |     |     | Suggested | node property | corrections |     |
| --- | --- | --- | --- | --- | --- | --- | --- | --------- | ------------- | ----------- | --- |
Character)
|       |                 |     |                        |     |         |            |     | Property:  | "Daemon    | Targaryen" |      |
| ----- | --------------- | --- | ---------------------- | --- | ------- | ---------- | --- | ---------- | ---------- | ---------- | ---- |
| WHERE | toLower(s.name) |     |                        | =   | ’daemon | targaryen’ |     |            |            |            |      |
|       |                 |     |                        |     |         |            |     | Levenstein | similarity | score:     | 87.5 |
| WITH  | children        |     | + COLLECT(spouse_char) |     |         |            | as  |            |            |            |      |
allPeople!
|        |                |     |     |          |     |     |     | Property:  | "Aemon     | Targaryen" |       |
| ------ | -------------- | --- | --- | -------- | --- | --- | --- | ---------- | ---------- | ---------- | ----- |
| UNWIND | allPeople      |     | as  | person   |     |     |     |            |            |            |       |
|        |                |     |     |          |     |     |     | Levenstein | similarity | score:     | 83.87 |
| RETURN | count(DISTINCT |     |     | person). |     |     |     |            |            |            |       |

QueryEvaluator
| Property:  | "Aemond    | Targaryen" |       | Evaluation:Accept |     |     |     |
| ---------- | ---------- | ---------- | ----- | ----------------- | --- | --- | --- |
| Levenstein | similarity | score":    | 81.25 |                   |     |     |     |
Feedback:
| Other | semantically | relevant | suggestions: |     |     |     |     |
| ----- | ------------ | -------- | ------------ | --- | --- | --- | --- |
Thequerycorrectlyimplementstherequiredlogic.Ituses
| "Daemon | Targaryen", |     |     |                               |          |                              |                    |
| ------- | ----------- | --- | --- | ----------------------------- | -------- | ---------------------------- | ------------------ |
|         |             |     |     | twoseparateOPTIONAL           |          | MATCHclausestofindcharacters |                    |
| "Aemond | Targaryen", |     |     |                               |          |                              |                    |
|         |             |     |     | satisfyingeachcondition(child |          | of                           | Corlys,spouse      |
| "Daeron | Targaryen"  |     |     |                               |          |                              |                    |
|         |             |     |     | of Daemon),                   | combines | the results into             | a single list, and |
Relationships verification results: then counts the distinct characters in that list. This is a
--------------------------------- valid, though somewhat complex, way to implement an
| []                                       |                  |               |                  | ORconditionandcorrectlyanswerstheuser’squestion. |     |     |     |
| ---------------------------------------- | ---------------- | ------------- | ---------------- | ------------------------------------------------ | --- | --- | --- |
| VerificationModule:InstructionsGenerator |                  |               |                  | Interpreter                                      |     |     |     |
| Based on                                 | the verification | results, here | are the required | Answer:                                          |     |     |     |
correctionsforyourCypherquery:
Thereare3characterswhohaveCorlysVelaryonastheir
1.IntheCharacternode,thepropertyvalue‘corlysve-
fatheroraremarriedtoDaemonTargaryen.
laryon‘isincorrect.Replaceitwith‘CorlysVelaryon‘.
| 2. In the | Character node, | the property | value daemon   |     |     |     |     |
| --------- | --------------- | ------------ | -------------- | --- | --- | --- | --- |
| targaryen | is incorrect.   | Replace      | it with Daemon |     |     |     |     |
Targaryen.
FeedbackAggregator
| Your query | incorrectly used | an expression | in the WHERE |     |     |     |     |
| ---------- | ---------------- | ------------- | ------------ | --- | --- | --- | --- |
clause.Instead,usetwoseparateMATCHclausesforeach
condition:onetofindcharacters:hasFatherCorlys
| Velaryon, | and another | to find characters | :hasSpouse        |     |     |     |     |
| --------- | ----------- | ------------------ | ----------------- | --- | --- | --- | --- |
| Daemon    | Targaryen.  | Combine the        | results from both |     |     |     |     |
matches,thenunwindthelistandreturnthecountofdis-
tinctcharacters.Ensureyouusetheexact,case-sensitive
| namesCorlys | VelaryonandDaemon |     | Targaryenfor |     |     |     |     |
| ----------- | ----------------- | --- | ------------ | --- | --- | --- | --- |
the‘name‘property.
| (Query generation | attempt: | 2)  |     |     |     |     |     |
| ----------------- | -------- | --- | --- | --- | --- | --- | --- |
QueryGenerator
| OPTIONAL | MATCH |     |     |     |     |     |     |
| -------- | ----- | --- | --- | --- | --- | --- | --- |
(child:Character)-[:hasFather]->
| (:Character{name:     |       | ’Corlys Velaryon’}) |             |     |     |     |     |
| --------------------- | ----- | ------------------- | ----------- | --- | --- | --- | --- |
| WITH collect(DISTINCT |       | child)              | AS children |     |     |     |     |
| OPTIONAL              | MATCH |                     |             |     |     |     |     |
(spouse_char:Character)-
[:hasSpouse]-
| (:Character{name: |             | ’Daemon Targaryen’}) |     |     |     |     |     |
| ----------------- | ----------- | -------------------- | --- | --- | --- | --- | --- |
| WITH children     | + collect(  |                      |     |     |     |     |     |
| DISTINCT          | spouse_char |                      |     |     |     |     |     |
)
| AS all_chars          | UNWIND | all_chars | AS c |     |     |     |     |
| --------------------- | ------ | --------- | ---- | --- | --- | --- | --- |
| RETURN count(DISTINCT |        | c)        |      |     |     |     |     |
GraphDBExecutor
Queryoutcome:
[
{
| "count(DISTINCT |     | c)": 3 |     |     |     |     |     |
| --------------- | --- | ------ | --- | --- | --- | --- | --- |
}
]

AppendixC
Belowarethepredictedanswersandgeneratedcorrespond-
| ing Cypher      | queries on | the Sample | House IFC data     | using |     |     |     |
| --------------- | ---------- | ---------- | ------------------ | ----- | --- | --- | --- |
| our Multi-Agent | GraphRAG   | pipeline.  | The user questions |       |     |     |     |
andcorrespondingexpectedanswersaresourcedfrom(Iran-
manesh,Saadany,andVakaj2025).
Userquestion Expectedresponse GeneratedCypherquery Givenresponse
1.Howmanydoorsexist Thereare3doors. MATCH (d:IfcDoor) RETURN Thebuildingcontains3
| inthebuilding? |     |     |     | count(d) |     |     | doors. |
| -------------- | --- | --- | --- | -------- | --- | --- | ------ |
2.Whatisthevolumeof Thegrossvolumeofthe MATCH (s:IfcSpace) WHERE Thegrossvolumeofthe
theroofspace? roofspaceis76.47cubic s.Constraints.Level roofspaceis76465.52
|     |     | meters. |     | = ’Roof’                     | RETURN |     | m³.Thisvalueappears |
| --- | --- | ------- | --- | ---------------------------- | ------ | --- | ------------------- |
|     |     |         |     | s.BaseQuantities.GrossVolume |        |     | unusuallylarge.     |
3.Howmanystorey Thereare2storeyinthe MATCH (n:IfcBuildingStorey) Thebuildingcontains2
| existinthebuilding? |     | building |     | RETURN | count(n) |     | stories. |
| ------------------- | --- | -------- | --- | ------ | -------- | --- | -------- |
4.Whatisthegross Thegrossfloorareaof MATCH (space:IfcSpace) WHERE Thegrossfloorareaof
floorareaoftheentrance theentrancehallis8.69 toLower(space.Name) CONTAINS thespace’3-Entrance
|       |     |               |     | ’entrance | hall’ |     |                |
| ----- | --- | ------------- | --- | --------- | ----- | --- | -------------- |
| hall? |     | squaremeters. |     |           |       |     | hall’is8.69m². |
RETURN space.Name,
space.BaseQuantities.
GrossFloorArea
5.Whatisthe Theilluminanceunit MATCH (unit:IfcSIUnit) Thedefinedunitfor
illuminanceunitdefined definedinthefileisLux. WHERE unit.UnitType = illuminanceisLUX.
| inthefile? |     |     |     | ’ILLUMINANCEUNIT’ |     | RETURN |     |
| ---------- | --- | --- | --- | ----------------- | --- | ------ | --- |
unit.Name
6.IsthereaLaundryin Nothereisn’tany MATCH (s:IfcSpace) No,thedatabase
thebuilding? Laundryspaceinthe WHERE toLower(s.Name) containsnospace
|     |     | building. |     | CONTAINS | ’laundry’ | OR  | identifiedasaLaundry |
| --- | --- | --------- | --- | -------- | --------- | --- | -------------------- |
toLower(s.LongName)
|     |     |     |     | CONTAINS           | ’laundry’ | OR         |     |
| --- | --- | --- | --- | ------------------ | --------- | ---------- | --- |
|     |     |     |     | toLower(s.Identity |           | Data.Name) |     |
|     |     |     |     | CONTAINS           | ’laundry’ | RETURN     |     |
|     |     |     |     | count(s)           | > 0       |            |     |
7.Whatistheperimeter Theentrancehallhasa MATCH (s:IfcSpace) WHERE Thegrossperimeterof
oftheentrancehall? perimeterof12,810. toLower(s.Name) CONTAINS thespace’3-Entrance
|     |     |     |     | ’entrance | hall’ | RETURN s.Name, | hall’is12.81m. |
| --- | --- | --- | --- | --------- | ----- | -------------- | -------------- |
s.BaseQuantities.GrossPerimeter
8.Whatisthebuilding Theaddressis MATCH (b:IfcBuilding) Thebuildingaddressis
address? ’Westminster,London, -[:BUILDINGADDRESS]-> Westminster,London,
|     |     | UK’ |     | (pa:IfcPostalAddress) |            | RETURN   | UK.Somefieldsare |
| --- | --- | --- | --- | --------------------- | ---------- | -------- | ---------------- |
|     |     |     |     | pa.AddressLines,      |            | pa.Town, | missing.         |
|     |     |     |     | pa.Region,            | pa.Country |          |                  |
9.Whatisthe Theroofhasan MATCH (s:IfcSpace) WHERE Theunconnectedheight
unconnectedheightof unconnectedheightof s.Constraints.Level oftheroofspaceis1.00
| theroofspace? |     | 1000mm(1meter). |     | = ’Roof’               | RETURN |        | m.  |
| ------------- | --- | --------------- | --- | ---------------------- | ------ | ------ | --- |
|               |     |                 |     | s.Dimensions.Unbounded |        | Height |     |
10.Whatisthenameof Theprojectnameis MATCH (p:IfcProject) RETURN Theprojectisnamed
| theproject? |     | ’ProjectName’. |     | p.LongName |     |     | ProjectName. |
| ----------- | --- | -------------- | --- | ---------- | --- | --- | ------------ |
