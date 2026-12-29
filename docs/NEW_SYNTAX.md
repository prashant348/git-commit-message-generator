# New Commands Syntax for CLI

### tool name
 
Tool name: Conventional Generator
shortcut name will be: cogen
Main command: cogen

### Sub-Commands 

1. for generation: `gen`
2. for authentication: `auth`
3. for generation history: `log`

```CLI
cogen // print all the details about the tool like
cmds, options, version, etc

cogen gen // generates msg and opens in editor mode by default

cogen auth // gives all the auth detail

cogen log // print all the details about the log sub command etc 
```

### Sub-Commands Options

#### 1. for `gen` sub-command

Syntax:
```
cogen gen <option>
```

Options:
1. `--dry-run` generate and print only
2. `--commit` or `--yes` generate and commit without confirmation
3. `--copy` generate and copy to clipboard
4. `--context` "..." to give extra context to generate (and opens in editor mode)
5. `--model` "..." model override and generate (and opens in editor mode)
6. `--include-unstaged-preview` i dont know about this cmd, give it suitable job

#### 2. for `auth` sub-command

Syntax:
```
cogen auth <option>
```

Options: 
1. `--set-api-key` "..." to set new api key
2. `--remove-api-key` to remove current api key
3. `--set-model` "..." to set new ai model

#### 3. for `log` sub-command

Syntax:
```
cogen auth <option>
```

Options
1. `--prev` or `--latest` print exactly the latest generated commit msg text file content (via gen-history/ folder)
2. `--list` print all the generated commin msg text files name (from the folder gen-history/)
3. `--filename` "..." print the exact git commit msg text file content
4. `--all` print the content of all the git commit msg text files in sequence from latest to old

### Generated commit msg history

- every generated commit message should be stored in gen-history/ folder with files name like current_date_and_time.txt

- if folder does not exist then auto create it and then save in it


## AUTH DETAIL STORING

- kuch aisa karo jisse ek secret read only file ho wahan par sara secret data store rahe like, api key, model name, etc. matlab usko access naa kar paye koyi, bas cli se hee set, remove, ho aur zarurat padein toh "get" bhi kardena like "--get-api-key" and "--get-model-name"  <- yeh toh mera maan'na hain koi aur better option ho toh voh kar dena 