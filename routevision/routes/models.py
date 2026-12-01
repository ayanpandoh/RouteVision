"""Leakage-safe route baselines and a masked GRU. Fitted on genuine source labels only."""
import copy,time
import numpy as np
from scipy.optimize import minimize_scalar
from scipy.special import softmax
from sklearn.ensemble import RandomForestClassifier
from sklearn.preprocessing import StandardScaler
from .distance import distance as dtw

class FeatureTemplate:
    """Training-class centroids in standardized engineered-feature space."""
    def fit(self,X,y):
        self.scaler=StandardScaler().fit(X);z=self.scaler.transform(X);self.classes_=np.unique(y)
        self.centers=np.array([z[y==c].mean(0) for c in self.classes_]);return self
    def predict_proba(self,X):
        d=((self.scaler.transform(X)[:,None]-self.centers)**2).mean(2)
        return softmax(-d,axis=1)

class DTWNeighbors:
    """Class-balanced training exemplars; zero-mean origin, physical yards retained."""
    def __init__(self,per_class=20,seed=42):self.per_class=per_class;self.seed=seed
    def fit(self,sequences,y):
        self.classes_=np.unique(y);rng=np.random.default_rng(self.seed);self.paths=[];self.labels=[]
        for c in self.classes_:
            ix=np.flatnonzero(y==c);ix=rng.choice(ix,min(self.per_class,len(ix)),replace=False)
            for i in ix:self.paths.append(sequences[i]);self.labels.append(c)
        return self
    def predict_proba(self,sequences):
        rows=[]
        for seq in sequences:
            distances=np.array([dtw(seq,p) for p in self.paths])
            byclass=np.array([np.min(distances[np.array(self.labels)==c]) for c in self.classes_])
            rows.append(softmax(-byclass/3))
        return np.array(rows)

def forest(seed=42,depth=None):
    return RandomForestClassifier(n_estimators=160,max_depth=depth,min_samples_leaf=2,class_weight='balanced_subsample',random_state=seed,n_jobs=2)

def temperature_fit(prob,y):
    logits=np.log(np.clip(prob,1e-8,1))
    fit=minimize_scalar(lambda t:float(-np.log(np.clip(softmax(logits/t,axis=1)[np.arange(len(y)),y],1e-8,1)).mean()),bounds=(.25,5),method='bounded')
    return float(fit.x)

def calibrated(prob,temp):return softmax(np.log(np.clip(prob,1e-8,1))/temp,axis=1)

def confidence_threshold(prob,y,target_precision=.8,min_accepted=10):
    """Chosen on validation set; 1.01 rejects everything when evidence is insufficient."""
    pred=prob.argmax(1);conf=prob.max(1)
    for threshold in np.linspace(.25,.95,15):
        ok=conf>=threshold
        if ok.sum()>=min_accepted and np.mean(pred[ok]==y[ok])>=target_precision:return float(threshold)
    return 1.01

def build_gru(channels,n_classes,hidden=48):
    import torch
    from torch import nn
    class RouteGRU(nn.Module):
        def __init__(self):
            super().__init__();self.gru=nn.GRU(channels,hidden,batch_first=True);self.head=nn.Linear(hidden,n_classes)
        def forward(self,x,lengths):
            packed=nn.utils.rnn.pack_padded_sequence(x,lengths.cpu(),batch_first=True,enforce_sorted=False)
            _,h=self.gru(packed);return self.head(h[-1])
    return RouteGRU()

def sequence_batch(sequences,device):
    import torch
    lengths=torch.tensor([len(s) for s in sequences],dtype=torch.long)
    x=np.zeros((len(sequences),int(lengths.max()),sequences[0].shape[1]),np.float32)
    for i,s in enumerate(sequences):x[i,:len(s)]=s
    return torch.from_numpy(x).to(device),lengths

def train_gru(train,y,val,vy,n_classes,epochs=12,seed=42,device='cpu'):
    import torch
    torch.manual_seed(seed);np.random.seed(seed)
    model=build_gru(train[0].shape[1],n_classes).to(device)
    # Channel normalization fitted ONLY on valid training timesteps.
    stack=np.concatenate(train);mean=stack.mean(0);std=stack.std(0);std[std<1e-5]=1
    train=[((s-mean)/std).astype(np.float32) for s in train];val=[((s-mean)/std).astype(np.float32) for s in val]
    counts=np.bincount(y,minlength=n_classes);weight=len(y)/(n_classes*np.maximum(counts,1))
    loss_fn=torch.nn.CrossEntropyLoss(weight=torch.tensor(weight,dtype=torch.float32,device=device))
    opt=torch.optim.AdamW(model.parameters(),lr=.001,weight_decay=.001)
    best=None;best_loss=float('inf');history=[];rng=np.random.default_rng(seed)
    for epoch in range(epochs):
        model.train()
        order=rng.permutation(len(y))
        for pos in range(0,len(order),64):
            ix=order[pos:pos+64];x,l=sequence_batch([train[i] for i in ix],device);target=torch.tensor(y[ix],device=device)
            opt.zero_grad();loss=loss_fn(model(x,l),target);loss.backward();torch.nn.utils.clip_grad_norm_(model.parameters(),1);opt.step()
        model.eval()
        with torch.no_grad():
            x,l=sequence_batch(val,device);vl=float(loss_fn(model(x,l),torch.tensor(vy,device=device)).cpu())
        history.append({'epoch':epoch+1,'validation_loss':vl})
        if vl<best_loss:best_loss=vl;best=copy.deepcopy(model.state_dict())
    model.load_state_dict(best)
    return model,mean,std,history

def gru_proba(model,sequences,mean,std,device):
    import torch
    model.eval();out=[]
    with torch.no_grad():
        for pos in range(0,len(sequences),64):
            batch=[((s-mean)/std).astype(np.float32) for s in sequences[pos:pos+64]]
            x,l=sequence_batch(batch,device);out.append(torch.softmax(model(x,l),1).cpu().numpy())
    return np.concatenate(out)
