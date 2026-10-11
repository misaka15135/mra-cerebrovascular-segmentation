"""Small native-volume U-Net; one image input, independent vessel/anatomy heads."""
import torch
from torch import nn
from torch.nn import functional as F

class Block(nn.Module):
    def __init__(self,inside,outside):
        super().__init__()
        self.layers=nn.Sequential(nn.Conv3d(inside,outside,3,padding=1,bias=False),
            nn.GroupNorm(4,outside),nn.LeakyReLU(.01,inplace=True),
            nn.Conv3d(outside,outside,3,padding=1,bias=False),
            nn.GroupNorm(4,outside),nn.LeakyReLU(.01,inplace=True))
    def forward(self,x):return self.layers(x)

class OutcomeUNet(nn.Module):
    def __init__(self,num_classes=40,base=16):
        super().__init__(); self.num_classes=num_classes;self.base=base
        self.e0=Block(1,base);self.e1=Block(base,base*2);self.e2=Block(base*2,base*4)
        self.d1=Block(base*6,base*2);self.d0=Block(base*3,base)
        self.vessel_head=nn.Conv3d(base,1,1);self.semantic_head=nn.Conv3d(base,num_classes,1)
    def forward(self,image):
        x0=self.e0(image);x1=self.e1(F.max_pool3d(x0,2));x2=self.e2(F.max_pool3d(x1,2))
        y1=self.d1(torch.cat([F.interpolate(x2,size=x1.shape[2:],mode='trilinear',align_corners=False),x1],1))
        y0=self.d0(torch.cat([F.interpolate(y1,size=x0.shape[2:],mode='trilinear',align_corners=False),x0],1))
        return {'vessel':self.vessel_head(y0),'semantic':self.semantic_head(y0)}
