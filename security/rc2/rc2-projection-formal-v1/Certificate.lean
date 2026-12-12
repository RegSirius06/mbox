import Projection

set_option autoImplicit false
set_option maxRecDepth 10000
set_option maxHeartbeats 0

namespace MBoxProjection

def keepRC2 : Keep := fun n => !(["MBoxAutoUse", "F_MBoxAutoWire1", "F_MBoxAutoWire2", "F_MBoxAutoWire3", "F_MBoxAutoWire4", "F_MBoxAutoWire5", "F_MBoxAutoWire6"]).contains n

def originalHeader : String := "theory MBox_RC2_Joint_Noise_Bind_Resume_V1\nbegin\n\nbuiltins: diffie-hellman, symmetric-encryption, hashing\nfunctions: mix/2, pskhash/2, expand/2, mac/2"

def originalRules : List Schema := [
  ⟨"ProvisionOrigin", "",
    [⟨"Fr", false, ["~s"]⟩],
    [],
    [⟨"Origin", true, ["~s"]⟩, ⟨"Out", false, ["'g'^~s"]⟩]⟩,
  ⟨"Provision", "",
    [⟨"Origin", true, ["s"]⟩, ⟨"Fr", false, ["~c"]⟩, ⟨"Fr", false, ["~p"]⟩, ⟨"Fr", false, ["~ident"]⟩],
    [⟨"Profile", false, ["~c", "'g'^s", "~ident"]⟩],
    [⟨"Cred", true, ["~c", "'g'^s", "~p", "~ident"]⟩, ⟨"ServerCred", true, ["~c", "s", "~p", "~ident"]⟩, ⟨"Out", false, ["<~c,'g'^s>"]⟩, ⟨"Out", false, ["~ident"]⟩]⟩,
  ⟨"RevealPSK", "",
    [⟨"ServerCred", true, ["c", "s", "p", "ident"]⟩],
    [⟨"RevealPSK", false, ["c"]⟩],
    [⟨"Out", false, ["p"]⟩]⟩,
  ⟨"RevealStatic", "",
    [⟨"Origin", true, ["s"]⟩],
    [⟨"RevealStatic", false, ["'g'^s"]⟩],
    [⟨"Out", false, ["s"]⟩]⟩,
  ⟨"ClientOpen", "let proto = 'Noise_NKpsk0_25519_AESGCM_SHA256'\n      prologue = <'MBOX3-NOISE-CTRL2-RESUME2-NUL',c>\n      h0 = h(<proto,prologue>)\n      hpre = h(<h0,rs>)\n      ckP = mix(proto,p)\n      tempH = pskhash(proto,p)\n      hpsk = h(<hpre,tempH>)\n      xpub = 'g'^~x\n      h1 = h(<hpsk,xpub>)\n      ckE = mix(ckP,xpub)\n      es = rs^~x\n      ck1 = mix(ckE,es)\n      k1 = expand(ckE,es)\n      ct1 = senc(<<'MBD3',ident>,h1>,k1)\n      after1 = h(<h1,ct1>)\n  in",
    [⟨"Cred", true, ["c", "rs", "p", "ident"]⟩, ⟨"Fr", false, ["~x"]⟩],
    [⟨"ClientOpenIssued", false, ["c", "xpub"]⟩],
    [⟨"IState", false, ["c", "~x", "xpub", "ck1", "after1", "ident"]⟩, ⟨"Out", false, ["<c,xpub,ct1>"]⟩]⟩,
  ⟨"ServerOpenHandshake", "let proto = 'Noise_NKpsk0_25519_AESGCM_SHA256'\n      prologue = <'MBOX3-NOISE-CTRL2-RESUME2-NUL',c>\n      rs = 'g'^s\n      h0 = h(<proto,prologue>)\n      hpre = h(<h0,rs>)\n      ckP = mix(proto,p)\n      tempH = pskhash(proto,p)\n      hpsk = h(<hpre,tempH>)\n      h1 = h(<hpsk,xpub>)\n      ckE = mix(ckP,xpub)\n      es = xpub^s\n      ck1 = mix(ckE,es)\n      k1 = expand(ckE,es)\n      ct1 = senc(<<'MBD3',ident>,h1>,k1)\n      after1 = h(<h1,ct1>)\n      ypub = 'g'^~y\n      h2 = h(<after1,ypub>)\n      ckY = mix(ck1,ypub)\n      ee = xpub^~y\n      ck2 = mix(ckY,ee)\n      k2 = expand(ckY,ee)\n      ct2 = senc(<<'MBD3',~sid>,h2>,k2)\n      hf = h(<h2,ct2>)\n      controlSecret = mac(ck2,'MBOX-NOISE-CONTROL-EXPORT-V1-NUL')\n      controlKey = mac(controlSecret,<'MBOX-HTTP-CONTROL-V2-NUL-KEY-NUL',hf,~sid>)\n      upKey = expand(ck2,'split-c1')\n      downKey = expand(ck2,'split-c2')\n  in",
    [⟨"ServerCred", true, ["c", "s", "p", "ident"]⟩, ⟨"In", false, ["<c,xpub,ct1>"]⟩, ⟨"Fr", false, ["~y"]⟩, ⟨"Fr", false, ["~sid"]⟩],
    [⟨"NoiseSplit", false, ["'server'", "c", "~sid"]⟩, ⟨"ControlSecretExported", false, ["'server'", "c", "~sid", "controlSecret"]⟩, ⟨"ControlKeyDerived", false, ["'server'", "c", "~sid", "hf", "controlKey", "upKey", "downKey"]⟩, ⟨"ServerNoiseHandshakeComplete", false, ["c", "~sid", "hf", "controlKey", "upKey", "downKey"]⟩],
    [⟨"PendingInitialRoot", false, ["c", "~sid", "ypub", "hf", "controlKey", "upKey", "downKey", "ident", "ct2"]⟩]⟩,
  ⟨"RegisterInitialRoot", "",
    [⟨"PendingInitialRoot", false, ["c", "sid", "ypub", "hf", "controlKey", "upKey", "downKey", "ident", "ct2"]⟩],
    [⟨"ServerCandidate", false, ["c", "sid", "hf", "controlKey", "upKey", "downKey"]⟩, ⟨"JointRegistered", false, ["c", "sid", "sid", "hf", "controlKey", "upKey", "downKey"]⟩],
    [⟨"ServerRootPending", false, ["c", "sid", "controlKey", "upKey", "downKey", "ident"]⟩, ⟨"ServerCarrierKey", true, ["c", "sid", "controlKey", "upKey", "downKey"]⟩, ⟨"Out", false, ["<c,ypub,ct2>"]⟩, ⟨"Out", false, ["sid"]⟩]⟩,
  ⟨"ClientComplete", "let h2 = h(<after1,ypub>)\n      ckY = mix(ck1,ypub)\n      ee = ypub^x\n      ck2 = mix(ckY,ee)\n      k2 = expand(ckY,ee)\n      ct2 = senc(<<'MBD3',sid>,h2>,k2)\n      hf = h(<h2,ct2>)\n      controlSecret = mac(ck2,'MBOX-NOISE-CONTROL-EXPORT-V1-NUL')\n      controlKey = mac(controlSecret,<'MBOX-HTTP-CONTROL-V2-NUL-KEY-NUL',hf,sid>)\n      upKey = expand(ck2,'split-c1')\n      downKey = expand(ck2,'split-c2')\n  in",
    [⟨"IState", false, ["c", "x", "xpub", "ck1", "after1", "ident"]⟩, ⟨"In", false, ["<c,ypub,ct2>"]⟩],
    [⟨"NoiseSplit", false, ["'client'", "c", "sid"]⟩, ⟨"ControlSecretExported", false, ["'client'", "c", "sid", "controlSecret"]⟩, ⟨"ControlKeyDerived", false, ["'client'", "c", "sid", "hf", "controlKey", "upKey", "downKey"]⟩, ⟨"ClientNoiseComplete", false, ["c", "sid", "hf", "controlKey", "upKey", "downKey"]⟩, ⟨"JointCompleted", false, ["c", "sid", "sid", "hf", "controlKey", "upKey", "downKey"]⟩],
    [⟨"ClientRootPending", false, ["c", "sid", "controlKey", "upKey", "downKey", "ident"]⟩, ⟨"ClientCarrierKey", true, ["c", "sid", "controlKey", "upKey", "downKey"]⟩]⟩,
  ⟨"RevealCarrierControlKey", "",
    [⟨"ServerCarrierKey", true, ["c", "sid", "controlKey", "upKey", "downKey"]⟩],
    [⟨"CarrierControlKeyRevealed", false, ["c", "sid", "controlKey"]⟩],
    [⟨"Out", false, ["controlKey"]⟩]⟩,
  ⟨"ClientBindProof", "",
    [⟨"ClientRootPending", false, ["c", "root", "rootKey", "upKey", "downKey", "ident"]⟩, ⟨"Fr", false, ["~aptcpSID"]⟩],
    [⟨"ClientBindProofIssued", false, ["c", "root", "~aptcpSID", "rootKey"]⟩],
    [⟨"ClientBindSent", false, ["c", "root", "rootKey", "upKey", "downKey", "ident", "~aptcpSID"]⟩, ⟨"Out", false, ["<root,~aptcpSID,\n      mac(rootKey,<'MBOX/MBD3/LOCAL-BINDING/v1-NUL','client','NUL',~aptcpSID>)>"]⟩]⟩,
  ⟨"ServerBindProof", "",
    [⟨"ServerRootPending", false, ["c", "root", "rootKey", "upKey", "downKey", "ident"]⟩, ⟨"In", false, ["<root,aptcpSID,\n      mac(rootKey,<'MBOX/MBD3/LOCAL-BINDING/v1-NUL','client','NUL',aptcpSID>)>"]⟩],
    [⟨"ServerBindAccepted", false, ["c", "root", "aptcpSID", "rootKey"]⟩, ⟨"RootBound", false, ["c", "root", "rootKey", "aptcpSID"]⟩],
    [⟨"ServerRootBound", true, ["c", "root", "rootKey", "upKey", "downKey", "ident", "aptcpSID"]⟩, ⟨"Out", false, ["<root,aptcpSID,\n      mac(rootKey,<'MBOX/MBD3/LOCAL-BINDING/v1-NUL','server','NUL',aptcpSID>)>"]⟩]⟩,
  ⟨"ClientBindAccept", "",
    [⟨"ClientBindSent", false, ["c", "root", "rootKey", "upKey", "downKey", "ident", "aptcpSID"]⟩, ⟨"In", false, ["<root,aptcpSID,\n      mac(rootKey,<'MBOX/MBD3/LOCAL-BINDING/v1-NUL','server','NUL',aptcpSID>)>"]⟩],
    [⟨"ClientAPTBound", false, ["c", "root", "aptcpSID", "rootKey"]⟩],
    [⟨"ClientRootBound", true, ["c", "root", "rootKey", "upKey", "downKey", "ident", "aptcpSID"]⟩]⟩,
  ⟨"ClientResumeOpen", "let proto = 'Noise_NKpsk0_25519_AESGCM_SHA256'\n      prologue = <'MBOX3-NOISE-CTRL2-RESUME2-NUL',c>\n      h0 = h(<proto,prologue>)\n      hpre = h(<h0,rs>)\n      ckP = mix(proto,p)\n      tempH = pskhash(proto,p)\n      hpsk = h(<hpre,tempH>)\n      xpub = 'g'^~rx\n      h1 = h(<hpsk,xpub>)\n      ckE = mix(ckP,xpub)\n      es = rs^~rx\n      ck1 = mix(ckE,es)\n      k1 = expand(ckE,es)\n      resumeProof = mac(rootKey,\n        <'MBOX/MBD3/LOCAL-BINDING/v1-NUL','carrier-resume-v2','NUL',root,xpub>)\n      ct1 = senc(<<'MBD3',ident,root,resumeProof>,h1>,k1)\n      after1 = h(<h1,ct1>)\n  in",
    [⟨"Cred", true, ["c", "rs", "p", "ident"]⟩, ⟨"ClientRootBound", true, ["c", "root", "rootKey", "upRoot", "downRoot", "ident", "aptcpSID"]⟩, ⟨"Fr", false, ["~rx"]⟩],
    [⟨"ResumeProofIssued", false, ["c", "root", "xpub", "rootKey"]⟩, ⟨"ResumeIssued", false, ["c", "root", "xpub"]⟩],
    [⟨"IResume", false, ["c", "root", "~rx", "xpub", "ck1", "after1", "ident"]⟩, ⟨"Out", false, ["<c,xpub,ct1>"]⟩]⟩,
  ⟨"ServerResumeHandshake", "let proto = 'Noise_NKpsk0_25519_AESGCM_SHA256'\n      prologue = <'MBOX3-NOISE-CTRL2-RESUME2-NUL',c>\n      rs = 'g'^s\n      h0 = h(<proto,prologue>)\n      hpre = h(<h0,rs>)\n      ckP = mix(proto,p)\n      tempH = pskhash(proto,p)\n      hpsk = h(<hpre,tempH>)\n      h1 = h(<hpsk,xpub>)\n      ckE = mix(ckP,xpub)\n      es = xpub^s\n      ck1 = mix(ckE,es)\n      k1 = expand(ckE,es)\n      ct1 = senc(<<'MBD3',ident,root,proof>,h1>,k1)\n      after1 = h(<h1,ct1>)\n      ypub = 'g'^~ry\n      h2 = h(<after1,ypub>)\n      ckY = mix(ck1,ypub)\n      ee = xpub^~ry\n      ck2 = mix(ckY,ee)\n      k2 = expand(ckY,ee)\n      ct2 = senc(<<'MBD3',~sid2>,h2>,k2)\n      hf2 = h(<h2,ct2>)\n      controlSecret2 = mac(ck2,'MBOX-NOISE-CONTROL-EXPORT-V1-NUL')\n      carrierKey2 = mac(controlSecret2,\n        <'MBOX-HTTP-CONTROL-V2-NUL-KEY-NUL',hf2,~sid2>)\n      upKey2 = expand(ck2,'split-c1')\n      downKey2 = expand(ck2,'split-c2')\n  in",
    [⟨"ServerCred", true, ["c", "s", "p", "ident"]⟩, ⟨"In", false, ["<c,xpub,ct1>"]⟩, ⟨"Fr", false, ["~ry"]⟩, ⟨"Fr", false, ["~sid2"]⟩],
    [⟨"NoiseSplit", false, ["'server'", "c", "~sid2"]⟩, ⟨"ControlSecretExported", false, ["'server'", "c", "~sid2", "controlSecret2"]⟩, ⟨"ControlKeyDerived", false, ["'server'", "c", "~sid2", "hf2", "carrierKey2", "upKey2", "downKey2"]⟩, ⟨"ServerResumeHandshakeComplete", false, ["c", "root", "~sid2", "xpub", "hf2", "carrierKey2", "upKey2", "downKey2"]⟩],
    [⟨"PendingResume", false, ["c", "root", "xpub", "proof", "ident", "~sid2", "ypub", "hf2", "carrierKey2", "upKey2", "downKey2", "ct2"]⟩]⟩,
  ⟨"ServerAuthorizeResume", "",
    [⟨"PendingResume", false, ["c", "root", "xpub", "mac(rootKey,<'MBOX/MBD3/LOCAL-BINDING/v1-NUL','carrier-resume-v2','NUL',root,xpub>)", "ident", "sid2", "ypub", "hf2", "carrierKey2", "upKey2", "downKey2", "ct2"]⟩, ⟨"ServerRootBound", true, ["c", "root", "rootKey", "upRoot", "downRoot", "ident", "aptcpSID"]⟩],
    [⟨"ResumeAuthorized", false, ["c", "root", "xpub", "rootKey"]⟩],
    [⟨"AuthorizedResume", false, ["c", "root", "xpub", "rootKey", "ident", "sid2", "ypub", "hf2", "carrierKey2", "upKey2", "downKey2", "ct2"]⟩]⟩,
  ⟨"RegisterResumeCandidate", "",
    [⟨"AuthorizedResume", false, ["c", "root", "xpub", "rootKey", "ident", "sid2", "ypub", "hf2", "carrierKey2", "upKey2", "downKey2", "ct2"]⟩],
    [⟨"ResumeCandidate", false, ["c", "root", "sid2", "xpub", "ypub", "hf2", "rootKey", "carrierKey2", "upKey2", "downKey2"]⟩, ⟨"JointRegistered", false, ["c", "root", "sid2", "hf2", "carrierKey2", "upKey2", "downKey2"]⟩],
    [⟨"ServerCarrierKey", true, ["c", "sid2", "carrierKey2", "upKey2", "downKey2"]⟩, ⟨"Out", false, ["<c,ypub,ct2>"]⟩, ⟨"Out", false, ["sid2"]⟩]⟩,
  ⟨"ClientResumeComplete", "let h2 = h(<after1,ypub>)\n      ckY = mix(ck1,ypub)\n      ee = ypub^rx\n      ck2 = mix(ckY,ee)\n      k2 = expand(ckY,ee)\n      ct2 = senc(<<'MBD3',sid2>,h2>,k2)\n      hf2 = h(<h2,ct2>)\n      controlSecret2 = mac(ck2,'MBOX-NOISE-CONTROL-EXPORT-V1-NUL')\n      carrierKey2 = mac(controlSecret2,\n        <'MBOX-HTTP-CONTROL-V2-NUL-KEY-NUL',hf2,sid2>)\n      upKey2 = expand(ck2,'split-c1')\n      downKey2 = expand(ck2,'split-c2')\n  in",
    [⟨"IResume", false, ["c", "root", "rx", "xpub", "ck1", "after1", "ident"]⟩, ⟨"In", false, ["<c,ypub,ct2>"]⟩],
    [⟨"NoiseSplit", false, ["'client'", "c", "sid2"]⟩, ⟨"ControlSecretExported", false, ["'client'", "c", "sid2", "controlSecret2"]⟩, ⟨"ControlKeyDerived", false, ["'client'", "c", "sid2", "hf2", "carrierKey2", "upKey2", "downKey2"]⟩, ⟨"ClientResumeComplete", false, ["c", "root", "sid2", "xpub", "ypub", "hf2", "carrierKey2", "upKey2", "downKey2"]⟩, ⟨"JointCompleted", false, ["c", "root", "sid2", "hf2", "carrierKey2", "upKey2", "downKey2"]⟩],
    [⟨"ClientCarrierKey", true, ["c", "sid2", "carrierKey2", "upKey2", "downKey2"]⟩]⟩
]

def originalFormula : String := "Ex c root a rhf rk ru rd sid ep yp hf ck uk dk #p #q #b #cb #e #z #i #j.\n    ServerCandidate(c,root,rhf,rk,ru,rd)@p\n    & ClientNoiseComplete(c,root,rhf,rk,ru,rd)@q\n    & ServerBindAccepted(c,root,a,rk)@b & ClientAPTBound(c,root,a,rk)@cb\n    & ResumeProofIssued(c,root,ep,rk)@e & ResumeAuthorized(c,root,ep,rk)@z\n    & ResumeCandidate(c,root,sid,ep,yp,hf,rk,ck,uk,dk)@i\n    & ClientResumeComplete(c,root,sid,ep,yp,hf,ck,uk,dk)@j\n    & #p < #q & #q < #b & #b < #cb & #cb < #e & #e < #z & #z < #i & #i < #j\n    & not (root = sid) & not (rk = ck)\n    & not (Ex #r. RevealPSK(c)@r)\n    & not (Ex pk #r. RevealStatic(pk)@r)\n    & not (Ex s k #r. CarrierControlKeyRevealed(c,s,k)@r)"

def originalGoal : Goal := ⟨[⟨"ServerCandidate", false, ["c", "root", "rhf", "rk", "ru", "rd"]⟩, ⟨"ClientNoiseComplete", false, ["c", "root", "rhf", "rk", "ru", "rd"]⟩, ⟨"ServerBindAccepted", false, ["c", "root", "a", "rk"]⟩, ⟨"ClientAPTBound", false, ["c", "root", "a", "rk"]⟩, ⟨"ResumeProofIssued", false, ["c", "root", "ep", "rk"]⟩, ⟨"ResumeAuthorized", false, ["c", "root", "ep", "rk"]⟩, ⟨"ResumeCandidate", false, ["c", "root", "sid", "ep", "yp", "hf", "rk", "ck", "uk", "dk"]⟩, ⟨"ClientResumeComplete", false, ["c", "root", "sid", "ep", "yp", "hf", "ck", "uk", "dk"]⟩],
  [("root", "sid"), ("rk", "ck")],
  [⟨"RevealPSK", [some "c"]⟩, ⟨"RevealStatic", [none]⟩, ⟨"CarrierControlKeyRevealed", [some "c", none, none]⟩]⟩

def restrictedHeader : String := "theory MBox_RC2_Joint_Noise_Bind_Resume_V1\nbegin\n\nbuiltins: diffie-hellman, symmetric-encryption, hashing\nfunctions: mix/2, pskhash/2, expand/2, mac/2"

def restrictedRules : List Schema := [
  ⟨"ProvisionOrigin", "",
    [⟨"Fr", false, ["~s"]⟩],
    [⟨"MBoxAutoUse", false, ["'ProvisionOrigin'"]⟩],
    [⟨"Origin", true, ["~s"]⟩, ⟨"Out", false, ["'g'^~s"]⟩]⟩,
  ⟨"Provision", "",
    [⟨"Origin", true, ["s"]⟩, ⟨"Fr", false, ["~c"]⟩, ⟨"Fr", false, ["~p"]⟩, ⟨"Fr", false, ["~ident"]⟩],
    [⟨"Profile", false, ["~c", "'g'^s", "~ident"]⟩, ⟨"MBoxAutoUse", false, ["'Provision'"]⟩],
    [⟨"Cred", true, ["~c", "'g'^s", "~p", "~ident"]⟩, ⟨"ServerCred", true, ["~c", "s", "~p", "~ident"]⟩, ⟨"Out", false, ["<~c,'g'^s>"]⟩, ⟨"Out", false, ["~ident"]⟩]⟩,
  ⟨"RevealPSK", "",
    [⟨"ServerCred", true, ["c", "s", "p", "ident"]⟩],
    [⟨"RevealPSK", false, ["c"]⟩, ⟨"MBoxAutoUse", false, ["'RevealPSK'"]⟩],
    [⟨"Out", false, ["p"]⟩]⟩,
  ⟨"RevealStatic", "",
    [⟨"Origin", true, ["s"]⟩],
    [⟨"RevealStatic", false, ["'g'^s"]⟩, ⟨"MBoxAutoUse", false, ["'RevealStatic'"]⟩],
    [⟨"Out", false, ["s"]⟩]⟩,
  ⟨"ClientOpen", "let proto = 'Noise_NKpsk0_25519_AESGCM_SHA256'\n      prologue = <'MBOX3-NOISE-CTRL2-RESUME2-NUL',c>\n      h0 = h(<proto,prologue>)\n      hpre = h(<h0,rs>)\n      ckP = mix(proto,p)\n      tempH = pskhash(proto,p)\n      hpsk = h(<hpre,tempH>)\n      xpub = 'g'^~x\n      h1 = h(<hpsk,xpub>)\n      ckE = mix(ckP,xpub)\n      es = rs^~x\n      ck1 = mix(ckE,es)\n      k1 = expand(ckE,es)\n      ct1 = senc(<<'MBD3',ident>,h1>,k1)\n      after1 = h(<h1,ct1>)\n  in",
    [⟨"Cred", true, ["c", "rs", "p", "ident"]⟩, ⟨"Fr", false, ["~x"]⟩],
    [⟨"ClientOpenIssued", false, ["c", "xpub"]⟩, ⟨"MBoxAutoUse", false, ["'ClientOpen'"]⟩],
    [⟨"IState", false, ["c", "~x", "xpub", "ck1", "after1", "ident"]⟩, ⟨"Out", false, ["<c,xpub,ct1>"]⟩, ⟨"F_MBoxAutoWire1", false, ["<c,xpub,ct1>"]⟩]⟩,
  ⟨"ServerOpenHandshake", "let proto = 'Noise_NKpsk0_25519_AESGCM_SHA256'\n      prologue = <'MBOX3-NOISE-CTRL2-RESUME2-NUL',c>\n      rs = 'g'^s\n      h0 = h(<proto,prologue>)\n      hpre = h(<h0,rs>)\n      ckP = mix(proto,p)\n      tempH = pskhash(proto,p)\n      hpsk = h(<hpre,tempH>)\n      h1 = h(<hpsk,xpub>)\n      ckE = mix(ckP,xpub)\n      es = xpub^s\n      ck1 = mix(ckE,es)\n      k1 = expand(ckE,es)\n      ct1 = senc(<<'MBD3',ident>,h1>,k1)\n      after1 = h(<h1,ct1>)\n      ypub = 'g'^~y\n      h2 = h(<after1,ypub>)\n      ckY = mix(ck1,ypub)\n      ee = xpub^~y\n      ck2 = mix(ckY,ee)\n      k2 = expand(ckY,ee)\n      ct2 = senc(<<'MBD3',~sid>,h2>,k2)\n      hf = h(<h2,ct2>)\n      controlSecret = mac(ck2,'MBOX-NOISE-CONTROL-EXPORT-V1-NUL')\n      controlKey = mac(controlSecret,<'MBOX-HTTP-CONTROL-V2-NUL-KEY-NUL',hf,~sid>)\n      upKey = expand(ck2,'split-c1')\n      downKey = expand(ck2,'split-c2')\n  in",
    [⟨"ServerCred", true, ["c", "s", "p", "ident"]⟩, ⟨"In", false, ["<c,xpub,ct1>"]⟩, ⟨"F_MBoxAutoWire1", false, ["<c,xpub,ct1>"]⟩, ⟨"Fr", false, ["~y"]⟩, ⟨"Fr", false, ["~sid"]⟩],
    [⟨"NoiseSplit", false, ["'server'", "c", "~sid"]⟩, ⟨"ControlSecretExported", false, ["'server'", "c", "~sid", "controlSecret"]⟩, ⟨"ControlKeyDerived", false, ["'server'", "c", "~sid", "hf", "controlKey", "upKey", "downKey"]⟩, ⟨"ServerNoiseHandshakeComplete", false, ["c", "~sid", "hf", "controlKey", "upKey", "downKey"]⟩, ⟨"MBoxAutoUse", false, ["'ServerOpenHandshake'"]⟩],
    [⟨"PendingInitialRoot", false, ["c", "~sid", "ypub", "hf", "controlKey", "upKey", "downKey", "ident", "ct2"]⟩]⟩,
  ⟨"RegisterInitialRoot", "",
    [⟨"PendingInitialRoot", false, ["c", "sid", "ypub", "hf", "controlKey", "upKey", "downKey", "ident", "ct2"]⟩],
    [⟨"ServerCandidate", false, ["c", "sid", "hf", "controlKey", "upKey", "downKey"]⟩, ⟨"JointRegistered", false, ["c", "sid", "sid", "hf", "controlKey", "upKey", "downKey"]⟩, ⟨"MBoxAutoUse", false, ["'RegisterInitialRoot'"]⟩],
    [⟨"ServerRootPending", false, ["c", "sid", "controlKey", "upKey", "downKey", "ident"]⟩, ⟨"ServerCarrierKey", true, ["c", "sid", "controlKey", "upKey", "downKey"]⟩, ⟨"Out", false, ["<c,ypub,ct2>"]⟩, ⟨"F_MBoxAutoWire2", false, ["<c,ypub,ct2>"]⟩, ⟨"Out", false, ["sid"]⟩]⟩,
  ⟨"ClientComplete", "let h2 = h(<after1,ypub>)\n      ckY = mix(ck1,ypub)\n      ee = ypub^x\n      ck2 = mix(ckY,ee)\n      k2 = expand(ckY,ee)\n      ct2 = senc(<<'MBD3',sid>,h2>,k2)\n      hf = h(<h2,ct2>)\n      controlSecret = mac(ck2,'MBOX-NOISE-CONTROL-EXPORT-V1-NUL')\n      controlKey = mac(controlSecret,<'MBOX-HTTP-CONTROL-V2-NUL-KEY-NUL',hf,sid>)\n      upKey = expand(ck2,'split-c1')\n      downKey = expand(ck2,'split-c2')\n  in",
    [⟨"IState", false, ["c", "x", "xpub", "ck1", "after1", "ident"]⟩, ⟨"In", false, ["<c,ypub,ct2>"]⟩, ⟨"F_MBoxAutoWire2", false, ["<c,ypub,ct2>"]⟩],
    [⟨"NoiseSplit", false, ["'client'", "c", "sid"]⟩, ⟨"ControlSecretExported", false, ["'client'", "c", "sid", "controlSecret"]⟩, ⟨"ControlKeyDerived", false, ["'client'", "c", "sid", "hf", "controlKey", "upKey", "downKey"]⟩, ⟨"ClientNoiseComplete", false, ["c", "sid", "hf", "controlKey", "upKey", "downKey"]⟩, ⟨"JointCompleted", false, ["c", "sid", "sid", "hf", "controlKey", "upKey", "downKey"]⟩, ⟨"MBoxAutoUse", false, ["'ClientComplete'"]⟩],
    [⟨"ClientRootPending", false, ["c", "sid", "controlKey", "upKey", "downKey", "ident"]⟩, ⟨"ClientCarrierKey", true, ["c", "sid", "controlKey", "upKey", "downKey"]⟩]⟩,
  ⟨"RevealCarrierControlKey", "",
    [⟨"ServerCarrierKey", true, ["c", "sid", "controlKey", "upKey", "downKey"]⟩],
    [⟨"CarrierControlKeyRevealed", false, ["c", "sid", "controlKey"]⟩, ⟨"MBoxAutoUse", false, ["'RevealCarrierControlKey'"]⟩],
    [⟨"Out", false, ["controlKey"]⟩]⟩,
  ⟨"ClientBindProof", "",
    [⟨"ClientRootPending", false, ["c", "root", "rootKey", "upKey", "downKey", "ident"]⟩, ⟨"Fr", false, ["~aptcpSID"]⟩],
    [⟨"ClientBindProofIssued", false, ["c", "root", "~aptcpSID", "rootKey"]⟩, ⟨"MBoxAutoUse", false, ["'ClientBindProof'"]⟩],
    [⟨"ClientBindSent", false, ["c", "root", "rootKey", "upKey", "downKey", "ident", "~aptcpSID"]⟩, ⟨"Out", false, ["<root,~aptcpSID,\n      mac(rootKey,<'MBOX/MBD3/LOCAL-BINDING/v1-NUL','client','NUL',~aptcpSID>)>"]⟩, ⟨"F_MBoxAutoWire3", false, ["<root,~aptcpSID,\n      mac(rootKey,<'MBOX/MBD3/LOCAL-BINDING/v1-NUL','client','NUL',~aptcpSID>)>"]⟩]⟩,
  ⟨"ServerBindProof", "",
    [⟨"ServerRootPending", false, ["c", "root", "rootKey", "upKey", "downKey", "ident"]⟩, ⟨"In", false, ["<root,aptcpSID,\n      mac(rootKey,<'MBOX/MBD3/LOCAL-BINDING/v1-NUL','client','NUL',aptcpSID>)>"]⟩, ⟨"F_MBoxAutoWire3", false, ["<root,aptcpSID,\n      mac(rootKey,<'MBOX/MBD3/LOCAL-BINDING/v1-NUL','client','NUL',aptcpSID>)>"]⟩],
    [⟨"ServerBindAccepted", false, ["c", "root", "aptcpSID", "rootKey"]⟩, ⟨"RootBound", false, ["c", "root", "rootKey", "aptcpSID"]⟩, ⟨"MBoxAutoUse", false, ["'ServerBindProof'"]⟩],
    [⟨"ServerRootBound", true, ["c", "root", "rootKey", "upKey", "downKey", "ident", "aptcpSID"]⟩, ⟨"Out", false, ["<root,aptcpSID,\n      mac(rootKey,<'MBOX/MBD3/LOCAL-BINDING/v1-NUL','server','NUL',aptcpSID>)>"]⟩, ⟨"F_MBoxAutoWire4", false, ["<root,aptcpSID,\n      mac(rootKey,<'MBOX/MBD3/LOCAL-BINDING/v1-NUL','server','NUL',aptcpSID>)>"]⟩]⟩,
  ⟨"ClientBindAccept", "",
    [⟨"ClientBindSent", false, ["c", "root", "rootKey", "upKey", "downKey", "ident", "aptcpSID"]⟩, ⟨"In", false, ["<root,aptcpSID,\n      mac(rootKey,<'MBOX/MBD3/LOCAL-BINDING/v1-NUL','server','NUL',aptcpSID>)>"]⟩, ⟨"F_MBoxAutoWire4", false, ["<root,aptcpSID,\n      mac(rootKey,<'MBOX/MBD3/LOCAL-BINDING/v1-NUL','server','NUL',aptcpSID>)>"]⟩],
    [⟨"ClientAPTBound", false, ["c", "root", "aptcpSID", "rootKey"]⟩, ⟨"MBoxAutoUse", false, ["'ClientBindAccept'"]⟩],
    [⟨"ClientRootBound", true, ["c", "root", "rootKey", "upKey", "downKey", "ident", "aptcpSID"]⟩]⟩,
  ⟨"ClientResumeOpen", "let proto = 'Noise_NKpsk0_25519_AESGCM_SHA256'\n      prologue = <'MBOX3-NOISE-CTRL2-RESUME2-NUL',c>\n      h0 = h(<proto,prologue>)\n      hpre = h(<h0,rs>)\n      ckP = mix(proto,p)\n      tempH = pskhash(proto,p)\n      hpsk = h(<hpre,tempH>)\n      xpub = 'g'^~rx\n      h1 = h(<hpsk,xpub>)\n      ckE = mix(ckP,xpub)\n      es = rs^~rx\n      ck1 = mix(ckE,es)\n      k1 = expand(ckE,es)\n      resumeProof = mac(rootKey,\n        <'MBOX/MBD3/LOCAL-BINDING/v1-NUL','carrier-resume-v2','NUL',root,xpub>)\n      ct1 = senc(<<'MBD3',ident,root,resumeProof>,h1>,k1)\n      after1 = h(<h1,ct1>)\n  in",
    [⟨"Cred", true, ["c", "rs", "p", "ident"]⟩, ⟨"ClientRootBound", true, ["c", "root", "rootKey", "upRoot", "downRoot", "ident", "aptcpSID"]⟩, ⟨"Fr", false, ["~rx"]⟩],
    [⟨"ResumeProofIssued", false, ["c", "root", "xpub", "rootKey"]⟩, ⟨"ResumeIssued", false, ["c", "root", "xpub"]⟩, ⟨"MBoxAutoUse", false, ["'ClientResumeOpen'"]⟩],
    [⟨"IResume", false, ["c", "root", "~rx", "xpub", "ck1", "after1", "ident"]⟩, ⟨"Out", false, ["<c,xpub,ct1>"]⟩, ⟨"F_MBoxAutoWire5", false, ["<c,xpub,ct1>"]⟩]⟩,
  ⟨"ServerResumeHandshake", "let proto = 'Noise_NKpsk0_25519_AESGCM_SHA256'\n      prologue = <'MBOX3-NOISE-CTRL2-RESUME2-NUL',c>\n      rs = 'g'^s\n      h0 = h(<proto,prologue>)\n      hpre = h(<h0,rs>)\n      ckP = mix(proto,p)\n      tempH = pskhash(proto,p)\n      hpsk = h(<hpre,tempH>)\n      h1 = h(<hpsk,xpub>)\n      ckE = mix(ckP,xpub)\n      es = xpub^s\n      ck1 = mix(ckE,es)\n      k1 = expand(ckE,es)\n      ct1 = senc(<<'MBD3',ident,root,proof>,h1>,k1)\n      after1 = h(<h1,ct1>)\n      ypub = 'g'^~ry\n      h2 = h(<after1,ypub>)\n      ckY = mix(ck1,ypub)\n      ee = xpub^~ry\n      ck2 = mix(ckY,ee)\n      k2 = expand(ckY,ee)\n      ct2 = senc(<<'MBD3',~sid2>,h2>,k2)\n      hf2 = h(<h2,ct2>)\n      controlSecret2 = mac(ck2,'MBOX-NOISE-CONTROL-EXPORT-V1-NUL')\n      carrierKey2 = mac(controlSecret2,\n        <'MBOX-HTTP-CONTROL-V2-NUL-KEY-NUL',hf2,~sid2>)\n      upKey2 = expand(ck2,'split-c1')\n      downKey2 = expand(ck2,'split-c2')\n  in",
    [⟨"ServerCred", true, ["c", "s", "p", "ident"]⟩, ⟨"In", false, ["<c,xpub,ct1>"]⟩, ⟨"F_MBoxAutoWire5", false, ["<c,xpub,ct1>"]⟩, ⟨"Fr", false, ["~ry"]⟩, ⟨"Fr", false, ["~sid2"]⟩],
    [⟨"NoiseSplit", false, ["'server'", "c", "~sid2"]⟩, ⟨"ControlSecretExported", false, ["'server'", "c", "~sid2", "controlSecret2"]⟩, ⟨"ControlKeyDerived", false, ["'server'", "c", "~sid2", "hf2", "carrierKey2", "upKey2", "downKey2"]⟩, ⟨"ServerResumeHandshakeComplete", false, ["c", "root", "~sid2", "xpub", "hf2", "carrierKey2", "upKey2", "downKey2"]⟩, ⟨"MBoxAutoUse", false, ["'ServerResumeHandshake'"]⟩],
    [⟨"PendingResume", false, ["c", "root", "xpub", "proof", "ident", "~sid2", "ypub", "hf2", "carrierKey2", "upKey2", "downKey2", "ct2"]⟩]⟩,
  ⟨"ServerAuthorizeResume", "",
    [⟨"PendingResume", false, ["c", "root", "xpub", "mac(rootKey,<'MBOX/MBD3/LOCAL-BINDING/v1-NUL','carrier-resume-v2','NUL',root,xpub>)", "ident", "sid2", "ypub", "hf2", "carrierKey2", "upKey2", "downKey2", "ct2"]⟩, ⟨"ServerRootBound", true, ["c", "root", "rootKey", "upRoot", "downRoot", "ident", "aptcpSID"]⟩],
    [⟨"ResumeAuthorized", false, ["c", "root", "xpub", "rootKey"]⟩, ⟨"MBoxAutoUse", false, ["'ServerAuthorizeResume'"]⟩],
    [⟨"AuthorizedResume", false, ["c", "root", "xpub", "rootKey", "ident", "sid2", "ypub", "hf2", "carrierKey2", "upKey2", "downKey2", "ct2"]⟩]⟩,
  ⟨"RegisterResumeCandidate", "",
    [⟨"AuthorizedResume", false, ["c", "root", "xpub", "rootKey", "ident", "sid2", "ypub", "hf2", "carrierKey2", "upKey2", "downKey2", "ct2"]⟩],
    [⟨"ResumeCandidate", false, ["c", "root", "sid2", "xpub", "ypub", "hf2", "rootKey", "carrierKey2", "upKey2", "downKey2"]⟩, ⟨"JointRegistered", false, ["c", "root", "sid2", "hf2", "carrierKey2", "upKey2", "downKey2"]⟩, ⟨"MBoxAutoUse", false, ["'RegisterResumeCandidate'"]⟩],
    [⟨"ServerCarrierKey", true, ["c", "sid2", "carrierKey2", "upKey2", "downKey2"]⟩, ⟨"Out", false, ["<c,ypub,ct2>"]⟩, ⟨"F_MBoxAutoWire6", false, ["<c,ypub,ct2>"]⟩, ⟨"Out", false, ["sid2"]⟩]⟩,
  ⟨"ClientResumeComplete", "let h2 = h(<after1,ypub>)\n      ckY = mix(ck1,ypub)\n      ee = ypub^rx\n      ck2 = mix(ckY,ee)\n      k2 = expand(ckY,ee)\n      ct2 = senc(<<'MBD3',sid2>,h2>,k2)\n      hf2 = h(<h2,ct2>)\n      controlSecret2 = mac(ck2,'MBOX-NOISE-CONTROL-EXPORT-V1-NUL')\n      carrierKey2 = mac(controlSecret2,\n        <'MBOX-HTTP-CONTROL-V2-NUL-KEY-NUL',hf2,sid2>)\n      upKey2 = expand(ck2,'split-c1')\n      downKey2 = expand(ck2,'split-c2')\n  in",
    [⟨"IResume", false, ["c", "root", "rx", "xpub", "ck1", "after1", "ident"]⟩, ⟨"In", false, ["<c,ypub,ct2>"]⟩, ⟨"F_MBoxAutoWire6", false, ["<c,ypub,ct2>"]⟩],
    [⟨"NoiseSplit", false, ["'client'", "c", "sid2"]⟩, ⟨"ControlSecretExported", false, ["'client'", "c", "sid2", "controlSecret2"]⟩, ⟨"ControlKeyDerived", false, ["'client'", "c", "sid2", "hf2", "carrierKey2", "upKey2", "downKey2"]⟩, ⟨"ClientResumeComplete", false, ["c", "root", "sid2", "xpub", "ypub", "hf2", "carrierKey2", "upKey2", "downKey2"]⟩, ⟨"JointCompleted", false, ["c", "root", "sid2", "hf2", "carrierKey2", "upKey2", "downKey2"]⟩, ⟨"MBoxAutoUse", false, ["'ClientResumeComplete'"]⟩],
    [⟨"ClientCarrierKey", true, ["c", "sid2", "carrierKey2", "upKey2", "downKey2"]⟩]⟩
]

def restrictedFormula : String := "Ex c root a rhf rk ru rd sid ep yp hf ck uk dk #p #q #b #cb #e #z #i #j.\n    ServerCandidate(c,root,rhf,rk,ru,rd)@p\n    & ClientNoiseComplete(c,root,rhf,rk,ru,rd)@q\n    & ServerBindAccepted(c,root,a,rk)@b & ClientAPTBound(c,root,a,rk)@cb\n    & ResumeProofIssued(c,root,ep,rk)@e & ResumeAuthorized(c,root,ep,rk)@z\n    & ResumeCandidate(c,root,sid,ep,yp,hf,rk,ck,uk,dk)@i\n    & ClientResumeComplete(c,root,sid,ep,yp,hf,ck,uk,dk)@j\n    & #p < #q & #q < #b & #b < #cb & #cb < #e & #e < #z & #z < #i & #i < #j\n    & not (root = sid) & not (rk = ck)\n    & not (Ex #r. RevealPSK(c)@r)\n    & not (Ex pk #r. RevealStatic(pk)@r)\n    & not (Ex s k #r. CarrierControlKeyRevealed(c,s,k)@r)"

def restrictedGoal : Goal := ⟨[⟨"ServerCandidate", false, ["c", "root", "rhf", "rk", "ru", "rd"]⟩, ⟨"ClientNoiseComplete", false, ["c", "root", "rhf", "rk", "ru", "rd"]⟩, ⟨"ServerBindAccepted", false, ["c", "root", "a", "rk"]⟩, ⟨"ClientAPTBound", false, ["c", "root", "a", "rk"]⟩, ⟨"ResumeProofIssued", false, ["c", "root", "ep", "rk"]⟩, ⟨"ResumeAuthorized", false, ["c", "root", "ep", "rk"]⟩, ⟨"ResumeCandidate", false, ["c", "root", "sid", "ep", "yp", "hf", "rk", "ck", "uk", "dk"]⟩, ⟨"ClientResumeComplete", false, ["c", "root", "sid", "ep", "yp", "hf", "ck", "uk", "dk"]⟩],
  [("root", "sid"), ("rk", "ck")],
  [⟨"RevealPSK", [some "c"]⟩, ⟨"RevealStatic", [none]⟩, ⟨"CarrierControlKeyRevealed", [some "c", none, none]⟩]⟩


-- All finite checks use kernel-checked reduction, not native_decide.
theorem rc2_header : originalHeader = restrictedHeader := by rfl
theorem rc2_schema_projection : restrictedRules.map (eraseSchema keepRC2) = originalRules := by decide
theorem rc2_formula : originalFormula = restrictedFormula := by rfl
theorem rc2_goal : originalGoal = restrictedGoal := by rfl
theorem rc2_visible_check : originalGoal.events.all (kept keepRC2) = true := by decide

theorem rc2_visible : Visible keepRC2 originalGoal.events := by
  exact List.all_eq_true.mp rc2_visible_check

-- Concrete theorem: the model-data equality is proved above, not assumed.
-- The semantic boundary consists of the common term interpretation and the
-- shared ambient (DY/Fresh) rules, which cannot use the private auxiliary names.
theorem rc2_reachability_transfer {S T N : Type} [DecidableEq T]
    (ambient : Ground T N → Prop) (ev : Eval S T) (ok : Admissible S)
    (ha : ∀ r, ambient r → Visible keepRC2 r.pre ∧ Visible keepRC2 r.acts ∧ Visible keepRC2 r.post)
    (h : ∃ rs, RunFrom (Allowed restrictedRules ambient ev ok) zeroBag [] rs ∧
      Holds restrictedGoal (compact (labels rs))) :
    ∃ rs, RunFrom (Allowed originalRules ambient ev ok) zeroBag [] rs ∧
      Holds originalGoal (compact (labels rs)) := by
  rw [← rc2_goal] at h
  exact transfer_exists keepRC2 originalRules restrictedRules ambient ev ok originalGoal
    rc2_schema_projection (ambient_fixed_of_visible keepRC2 ambient ha) rc2_visible h

#print axioms MBoxProjection.multiplicity_erase
#print axioms MBoxProjection.run_erase
#print axioms MBoxProjection.instantiate_erase
#print axioms MBoxProjection.observe_compact
#print axioms MBoxProjection.ordered_observe
#print axioms MBoxProjection.absent_observe
#print axioms MBoxProjection.ambient_fixed_of_visible
#print axioms MBoxProjection.transfer_exists
#print axioms MBoxProjection.rc2_header
#print axioms MBoxProjection.rc2_schema_projection
#print axioms MBoxProjection.rc2_formula
#print axioms MBoxProjection.rc2_goal
#print axioms MBoxProjection.rc2_visible
#print axioms MBoxProjection.rc2_reachability_transfer

end MBoxProjection
