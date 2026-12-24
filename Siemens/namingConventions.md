## NF005 Rule: Use `UpperCamelCase` for objects Identifiers for TIA Portal objects, such as:
>- `Blocks`, `Software Units`, `Technology Objects`, `Libraries`, `Projects`, `Namespaces`
>- PLC tag tables, PLC alarm text lists
>- Watch and force tables
>- Traces and measurements 
>are written using `UpperCamelCase` (`PascalCasing`).
>The following rules apply for `UpperCamelCase`:
>- The first character is a capital letter.
>- If an identifier is assembled out of multiple words, then the first character of each word is a capital letter.
>- There are no separators (e.g. hyphen or underscore) used for the optical separation of the identifier. For structuring and specialization purposes the sparingly use of the underscore (not more than three) is permitted.

| Sparingly                                                            | Excessive             |
| -------------------------------------------------------------------- | --------------------- |
| GetAxisData_PosAxis<br>GetAxisData_SpeedAxis<br>GetAxisData_SyncAxis | Get_Axis_Data_Pos_Axi |

## NF006 Rule: Use `lowerCamelCase` for code elements
>Identifiers for code elements, such as
>- `Variables`
>- PLC data types
>- Named value data types
>- Structures (`STRUCT`)
>- Parameters
>are written using `lowerCamelCase` (`camelCasing`).
>
>The following rules apply for the lowerCamelCase:
>- The first character is a non-capitalized (small) letter.
>- If an identifier is assembled out of multiple words, then the first character of the following word is capitalized.
>- The use of separators (e.g. hyphen or underscores) for the optical separation is not permitted.

## NF007 Rule: Use prefixes

### No prefix for formal parameters
Formal parameters of blocks are used without prefixes. When passing PLC data types or
Named value data types, the identifiers also do not carry a prefix.
>**Note**
```
 Formal parameters of blocks do not get a prefix (e. g. in / out / inOut).
```

### Temporary and static variables carry a prefix "temp" or "stat"/"ext"
To distinguish temporary and static internal variables clearly from formal parameters in the
code, the prefixes `temp` and `stat` are used.
To declare static interface parameters to PLC external systems (e.g. HMI, MES,...) in the static
area of an FB, these are marked with the prefix `ext`.
Justification: this measure makes it easier for the developer to distinguish between formal
parameters and local data. With this prefixing in place the access to a variable can be easily
defined and recognized.
>**Note**
```
Static variables inside global DBs do not have the prefix stat or ext.
```

### Instance data with prefix "inst" or "Inst"
Single instances as well as multi instances and parameter instances get a prefix. Single
instances get the prefix `Inst`, whereas multi instances and parameter instances get the prefix `inst`.
**Justification**: With the prefixes in place, it can be easier recognized, whether an (invalid)
access to instance data has been made.
>**Note** 
```
Data blocks derived from a PLC Data Type do not get a prefix Inst.
```

### PLC data type with prefix "type"
A PLC data type declaration gets the prefix `type`. The definition of a variable of this PLC data
type and the individual elements inside the PLC data type do not get a prefix.
**Justification**: This makes it easier for the developer of a function block to differentiate between PLC data types, Named value data types, function blocks and basic / system data types.
>**Note**
```
Data blocks derived from a PLC data type do not get a prefix Type or type.
```

### Named value data type with prefix "nvt"
A Named value data type declaration gets the prefix `nvt`. The definition of a variable of this
Named value data type and the individual elements inside the Named value data type do not
get a prefix.
**Justification**: This makes it easier for the developer of a function block to differentiate between Named value data types, PLC data types, function blocks and basic / system data types.
>**Note**
```
Variables derived from a Named value data type do not get a prefix nvt.
```

### For user irrelevant blocks and PLC data types with prefix "unpub"
If blocks and PLC data types of internal library elements are to be "hidden" for the user in the
Intellisense list, this can be implemented by prefixing them with `unpub`.
**Justification**: By using the prefix, the objects in the Intellisense list are moved to the end due to the alphabetical order.
Examples:
`Lib_UnpubObject` / `Lib_unpubTypeDataType` / `Lib_unpubNvtNamedValue`
## NF008 Rule: Write identifier of constants in UPPER_CASE
The names of constants (global and local constants) are written in UPPER_CASING - completely with capital letters (CAPITALS / UPPER_SNAKE_CASING / SCREAMING_SNAKE_CASE / ALL_CAPS). For separation and recognition purposes of
individual words or abbreviations, an underscore between the words or abbreviations shall be used.
The constants include the following elements:
- Global constants
- Local constants
- Elements in Named value data types
The following rules apply for constants in UPPER_CASING:
- The first character is a capital letter.
- All following characters are either capitals or numerals.
- If an identifier is assembled out of multiple words, the words are split by an underscore.
>**Note** 
```
TRUE and FALSE are also constants
```

## NF009 Rule: Limit the character set for identifiers
For all object and code identifiers the Latin alphabet (a-z, A-Z) and the Arabic numerals (0-9) as well as the underscore (\_) are to be used exclusively.

| Correct naming | Incorrect naming      |
| -------------- | -------------------- |
| tempMaxLength | temporary Variable 1 |
## NF010 Recommendation: Limit the length of identifiers
The overall length of a single identifier incl. prefix, suffix or library identifier shall not exceed 24 characters.
**Justification**: Since variable names in structures are assembled out of many identifiers, the
length of the identifier at the code location will become excessively long elsewise.
>**Example**:
```
instFeedConveyor024.releaseTransportSect1.gappingTimeLeft
```

## NF011 Recommendation: Use one abbreviation per identifier only
Multiple abbreviations shall not be used directly one after the other to realize the best possible readability. To reduce the number of used characters in an identifier, recommended
abbreviations are listed in the following table.
This table only contains the most commonly used abbreviations. The spelling of the
abbreviations must follow the rules for the particular use and needs to be adopted accordingly (capitalization).

| Abbrev. | Type                                |
| ------- | ----------------------------------- |
| Min     | Minimum                             |
| Max     | Maximum                             |
| Lim     | Limit                               |
| Act     | Actual, Current                     |
| Next    | Next value                          |
| Prev    | Previous value                      |
| Avg     | Average                             |
| Sum     | Total sum                           |
| Diff    | Difference                          |
| Cnt     | Count                               |
| Len     | Length                              |
| Pos     | Position                            |
| Ris     | Rising edge                         |
| Fal     | Falling edge                        |
| Old     | Old value (e.g. for edge detection) |
| Sim     | Simulated                           |
| Dir     | Direction                           |
| Err     | Error                               |
| Warn    | Warning                             |
| Cmd     | Command                             |
| Addr    | Address                             |
## NF012 Rule: Initialize in the appropriate format
The initialization (assignment of constant data) of variables shall be done in the appropriate format of the data type. This means that a WORD typed variable shall be initialized with 16#0001 instead of 16#01.
Initialization done in code shall use local symbolic constants, refer also to "RU005 Rule: Use local symbolic constants".
## NF014 Rule: Format SCL code meaningfully
It is recommended to use the Auto Format function of TIA Portal. The advantage of this is that all users work with the same formatting. Indentation is done automatically.
>**NOTE** 
```
TIA Portal may not be available, in that case use sensible, PASCAL-style indentation.
```
### 1. Preferable use of line comment `//`
There are two different types of comments:
- Comment sections `(*…*)` or multilingual comment sections `(/*…*/)` can span over multiple lines. It is used to describe a function or a code fragment.
- A line comment `//` describes a single line of code and is located at the end of the code line or in front of it.
To allow easy disabling of code fragments for debugging purposes only line comments `//` are permitted.
A comment provides information to the reader, why something has been done at this point in the code. The comment must not contain the code in redundant clear text. This means, it should not describe what is done – this is described already by the code itself. Instead the reason why something has been done should be described.
**Justification**: This avoids syntax problems caused by inserting and possibly nesting comment sections with `(*...*)` or `(/*...*/)`.

>**Note**:
```
You may use the button "comment". This way you don’t have to type in the comment signs manually. The engineering system supports this via menus, to comment selected blocks of texts with `//` or to the remove the comment signs.
```
### 2. Whitespaces in front of and behind operators
In front of and behind an operator a whitespace must be used.
### 3. Expressions are always placed into parenthesis
To support the order of interpretation, expressions are put into parenthesis in the desired interpretation order.

>**Example**:
```SCL
#tempSetFlag := FALSE
OR (#tempPositionAct > #MIN_POS)
OR (#tempPositionAct < #MAX_POS);
```
### 4. Condition and instructions are separated with a line break
A clear separation must be created between condition and instruction. This means, that after a condition (e.g. `THEN`) or after an alternative branch (e.g. `ELSE`) a line break must be used before an instruction is programmed. This rule applies in a similar way to the conditions of the other constructs (e.g. `CASE`, `FOR`, `WHILE`, `REPEAT`).
> **Example**:
```SCL
IF #isConnected THEN // Comment
; // Statement section IF
ELSE
; // Statement section ELSE
END_IF;
```

### 5. Line breaks in partial conditions
In more complex conditions it is helpful to put each partial condition into its own line, Operators are put in front of the condition.
>**Poorly readable example**:
```SCL
#tempResult := (#enable AND #tempEnableOld)
OR (#enable AND #isValid
AND NOT (#hasError OR #hasWarning)
);
```
>**Better readable example**:
```SCL
#tempResult := FALSE
OR (#enable AND #tempEnableOld)
OR (#enable AND #isValid AND NOT (#hasError OR #hasWarning))
; // semicolon in seperate line, so each line can be commented out
```
### 6. Proper indentation of conditions and instructions
Each instruction in the body of a control structure must be indented. If a single line is not enough, Boolean expressions will be continued on the next line.
Multiline conditions in `IF` statements are indented by two whitespaces. The `THEN` follows on a new line at the same indentation level as the `IF` . When the `IF` condition fits onto a single line, the `THEN` can be put at the end of the same line. In case the nesting depth is deeper, the `THEN` instruction will be put on its own line. A single closing bracket indicates the end of a nested condition. Operands are always at the beginning of the line.
These rules apply in a similar way for the conditions of the other control structures
(e.g. `CASE`, `FOR`, `WHILE`, `REPEAT`).

>**Example A1**:
```SCL
IF #enable //
AND #tempIsConnected
AND (
(#turnLeft XOR #turnRight)
OR (#statIsMaintenance AND #statIsManualMode)
) // Comment
THEN
; // Statement
ELSE
; // Statement
END_IF;
```
>**Example A2**:
```SCL
IF TRUE
AND #enable // Comment
AND #tempIsConnected
AND (FALSE
OR (#turnLeft XOR #turnRight)
OR (#statIsMaintenance AND #statIsManualMode)
) // Comment
THEN
; // Statement
ELSE
; // Statement
END_IF;
```
>**Example B**:
```SCL
IF #enable THEN
; // Statement
IF #tempIsReleased THEN
; // Statement
END_IF;
ELSE
; // Statement
END_IF;
```

## 6 Reusability
This chapter describes the rules and recommendations applicable to ensure the multiple use of program elements.
### RU001 Recommendation: Enable support for different target systems
Activate the simulation capabilities and usability for virtual PLCs via the project properties.
**Justification**: This ensures complete and full usability of the blocks during simulation or in virtual PLCs.
>**Note**
```
Adding these options for know-how protected program blocks potentially reduces the level of protection, as know-how protection depends on the executing target system, among other things.

In runtime environments that can be operated on a wide variety of PC systems, the level of protection cannot be as high as in a dedicated hardware CPU, for example.
```

### RU002 Rule: Version with libraries
Reusable Elements (e.g. FC, FB, PLC data types, Named value data types) which should not be changed by the user are provided as types in a library.
This means, that every change in the assigned version must be documented in their respective locations, such as the block header of a LAD block and the assigned version must be maintained.
When using a library and block types, the block version is managed by TIA Portal. In this case it is not necessary to manually maintain the version in the block properties. The change log remains untouched by this fact.
An upgrade of the library to the latest TIA Portal version does not require a change in the block and is therefore not a new version.

>**Note**
```
Before a block is inserted into a library, all necessary settings, such as auto numbering, know-how protection, simulation capabilities (via project properties) need to be done. Once the block is part of the library, the mentioned settings above are difficult to change afterwards.

The property "published" in the context of Software Units may be adjusted later without modifying the type.
```
#### Version numbers and their use
- The first released version always starts with 1.0.0 (refer to Table 6-1).
- The first digit (Major) describes the left most number.
- Compatible extension to the functionality the second digit (Minor) will be incremented, and the third digit reset.
- The third digit (Patch) in the software versioning indicates changes that do not include any functional enhancements and do not require any new documentation, e.g. purely bug fixes.
- With a new major release, containing new functionality and incompatible changes to the previous version, increase the first digit and reset the second and third digit.
- Each digit has a valid range between 0 and 999.

| Library                  | FB1       | FB2       | FC1       | FC2       | Comment                                                      |
| ------------------------ | --------- | --------- | --------- | --------- | ------------------------------------------------------------ |
| 1.0.0                    | 1.0.0     | 1.0.0     | 1.0.0     | -         | Released                                                     |
| ==1.0.1==                | ==1.0.1== | 1.0.0     | 1.0.0     | -         | Troubleshooting of FB1                                       |
| ==1.0.2==                | 1.0.1     | ==1.0.1== | 1.0.0     | -         | Optimization of FB2                                          |
| ==1.0.3==                | 1.0.1     | ==1.0.2== | 1.0.0     | -         | Adjusting Documentation of FB2                               |
| ==1.1.0==                | ==1.1.0== | 1.0.2     | 1.0.0     | -         | Compatible functional extension to FB1                       |
| ==1.2.0==                | ==1.2.0== | 1.0.2     | 1.0.0     | -         | Compatible functional extension to FB1                       |
| ==2.0.0==                | ==2.0.0== | 1.0.2     | ==2.0.0== | -         | Incompatible functional extension on FB1 and FC1             |
| ==2.0.1==                | 2.0.0     | ==1.0.3== | 2.0.0     | -         | Troubleshooting FB2                                          |
| (==3.0.0==)<br>==3.0.0== | 2.0.0     | 1.0.3     | 2.0.0     | ==1.0.0== | New function FC2, can be labeled as a major or minor release |
| ==3.0.1==                | 2.0.0     | 1.0.3     | ==2.0.1== | ==1.0.1== | Troubleshooting                                              |

> _Note: This table has been altered from source material to reflect consistent behaviour with rules_
### RU003 Rule: Keep only released types in released projects
Finalized projects contain only typified library elements, which are not in status "in test":
- Blocks (only functions and function blocks)
- PLC data types
- Named value data types
### RU004 Rule: Use only local variables
Within a reusable object (e. g. FCs, FBs, PLC Data types)
1. only local variables may be used. Global data must be passed in via the formal parameters of the block interface.
2. access to global constants is permitted for the definition of array limits for scaling different quantity structures. Refer also to "AL002 Recommendation: Define array boundary from 0 to a constant value".
The library conformity of a block or PLC data type indicates that none of the following access types are used:
- Accesses to global DBs and the use of single instance DBs
- Use of global timers and counters
- Use of global constants
- Access to PLC tags
When the mentioned requirements above are fulfilled, TIA Portal indicates this automatically in the block properties with a status "The object is library-conformant". This status can therefore be easily used to verify the compliance with this rule.